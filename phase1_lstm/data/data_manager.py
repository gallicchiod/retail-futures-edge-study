"""
Gold Data Manager - Versione Modulare Ristrutturata
Gestione RAM-only dei dati oro con interfaccia pulita e modulare.

ARCHITETTURA:
- Nessun salvataggio/caricamento CSV interno
- Interfaccia modulare: get_raw_data(), compute_features(), compute_labels()
- Tutti i dati passano in RAM (DataFrame in input/output)
- Gestione file delegata al chiamante (gold_train.py)
"""
import os
import json
import warnings
import logging
import pandas as pd
import numpy as np
import requests
import time
import re
from datetime import datetime, timedelta
from pathlib import Path
import pytz
from typing import Optional, Dict, Any, Tuple

from config.config_manager import ConfigManager
from algorithm.features.feature_engineering import FeatureEngineer
from algorithm.labelling.labelling_manager import LabellingManager
try:
    from algorithm.strategy.pivot_postprocessing import PivotPostProcessor
except Exception:
    PivotPostProcessor = None


class GoldDataManager:
    """
    DataManager modulare per dati oro.
    
    Principi:
    1. RAM-only: tutti i metodi ricevono e restituiscono DataFrame in memoria
    2. No I/O: nessun salvataggio/caricamento CSV interno
    3. Modulare: ogni step (fetch, features, labels) è una funzione separata
    4. Stateless: il chiamante gestisce persistenza e cache
    """
    
    def __init__(
        self,
        config_manager: Optional[ConfigManager] = None,
        verbose: bool = False,
        data_source_config_path: Optional[str] = None,
    ):
        """
        Inizializza DataManager modulare.
        
        Args:
            config_manager: ConfigManager con configurazione sistema
            verbose: Abilita output dettagliato
        """
        self.config = config_manager or ConfigManager()
        self.verbose = verbose
        self.logger = logging.getLogger(__name__)
        self._project_root = Path(__file__).resolve().parent.parent
        self._data_source_config_path = self._resolve_path(
            data_source_config_path
            or os.environ.get("GOLD_DATA_SOURCE_CONFIG_FILE")
            or "config/data_source_config.json"
        )
        self._data_source_config = self._load_data_source_config()
        
        # Pivot post-processing (legacy/optional)
        # Default OFF: enable explicitly via config key `strategy.enable_pivot_postprocessing: true`.
        self.pivot_processor = None
        try:
            enable_pivot_post = bool(self.config.get('strategy.enable_pivot_postprocessing', False))
        except Exception:
            enable_pivot_post = False
        if enable_pivot_post and PivotPostProcessor is not None:
            self.pivot_processor = PivotPostProcessor(self.config.get_config())
        
        # Strumento e granularità. Nessuna chiave API: i dati storici arrivano da
        # file locale (IBKR), non da un servizio remoto.
        self.symbol = self.config.get("data_manager.symbol", "MGC")
        self.interval = self.config.get("api.interval", "1min")
        self.fetch_days = self.config.get("data_manager.fetch_days", 120)
        
        # Timezone (Europe/Zurich per mercati europei)
        tz_name = self.config.get("data_manager.timezone", "Europe/Zurich")
        try:
            self._tz = pytz.timezone(tz_name)
        except Exception:
            self._tz = pytz.UTC
        self.timezone = tz_name
        
        # FIX-004: Feature warmup requirements (production-grade)
        live_cfg = self.config.get('live_requirements', {})
        self.feature_warmup_bars = live_cfg.get('feature_warmup_bars', 100)
        
        # Componenti modulari
        self.feature_engineer = FeatureEngineer(self.config)
        self.labeler = LabellingManager(self.config)
        
        if self.verbose:
            self.logger.info(f"✅ DataManager inizializzato: {self.symbol} @ {self.interval}, TZ={self.timezone}")
            self.logger.info(f"   Feature warmup: {self.feature_warmup_bars} bars")
            self.logger.info(
                "   Data source: "
                f"{self._data_source_config.get('mode')} / {self._data_source_config.get('source')}"
            )

    def _resolve_path(self, path_like: Optional[str]) -> Path:
        path = Path(str(path_like or "")).expanduser()
        if path.is_absolute():
            return path
        return (self._project_root / path).resolve()

    def _default_data_source_config(self) -> Dict[str, Any]:
        return {
            "mode": "deterministic",
            "source": "csv",
            "path": None,
            "historical_path": None,
            "stale_threshold_minutes": 5,
        }

    def _load_data_source_config(self) -> Dict[str, Any]:
        cfg = self._default_data_source_config()
        if not self._data_source_config_path.exists():
            return cfg
        try:
            loaded = json.loads(self._data_source_config_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"Invalid data source config {self._data_source_config_path}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise ValueError(f"Invalid data source config {self._data_source_config_path}: expected object")
        cfg.update(loaded)
        return cfg

    def get_data_source_config(self) -> Dict[str, Any]:
        return dict(self._data_source_config)

    def _resolve_market_data_path(
        self,
        *,
        train_id: Optional[str] = None,
        explicit_path: Optional[str] = None,
    ) -> Path:
        raw_path = explicit_path or self._data_source_config.get("path")
        if not raw_path:
            raise ValueError("Deterministic market data mode requires a CSV path")
        path_str = str(raw_path)
        if "<train_id>" in path_str:
            if not train_id:
                raise ValueError("Deterministic market data path contains <train_id> but no train_id was provided")
            path_str = path_str.replace("<train_id>", str(train_id))
        # Multi-asset: config/data_source_config.json hardcodes "storage/runs/" (gold's
        # namespace). Without this, a non-gold asset whose train_id happens to coincide
        # with gold's (e.g. both named train_20260601_000000) silently resolves into
        # GOLD's own run directory — confirmed 2026-07-22: the SP500 simulator read
        # gold's ACTIVE live OOS file this way and traded on gold prices under the SP500
        # label. Route through the asset-namespaced runs root instead. Gold's own
        # active_runs_root() == "storage/runs" → identity no-op (byte-identical).
        from algorithm.storage.artifact_resolver import active_runs_root
        root = active_runs_root()
        if root != "storage/runs" and path_str.startswith("storage/runs/"):
            path_str = root + "/" + path_str[len("storage/runs/"):]
        return self._resolve_path(path_str)

    def _read_market_csv(self, csv_path: Path) -> pd.DataFrame:
        if not csv_path.exists():
            raise FileNotFoundError(f"Market CSV not found: {csv_path}")
        df = pd.read_csv(csv_path, low_memory=False)
        if df.empty:
            raise ValueError(f"Market CSV is empty: {csv_path}")
        if "timestamp" not in df.columns:
            raise ValueError(f"Market CSV missing timestamp column: {csv_path}")
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
        if df.empty:
            raise ValueError(f"Market CSV has no valid timestamps: {csv_path}")
        return df

    def get_market_data(
        self,
        *,
        days: Optional[int] = None,
        train_id: Optional[str] = None,
        path: Optional[str] = None,
        force_relabel: bool = False,
    ) -> pd.DataFrame:
        mode = str(self._data_source_config.get("mode", "deterministic") or "deterministic").strip().lower()
        source = str(self._data_source_config.get("source", "csv") or "csv").strip().lower()

        if mode != "deterministic" or source != "csv":
            raise ValueError(
                f"Sorgente dati non supportata: mode='{mode}' source='{source}'. "
                "L'unica sorgente è il file locale (mode='deterministic', source='csv'). "
                "Il fetch remoto è stato rimosso.")
        csv_path = self._resolve_market_data_path(train_id=train_id, explicit_path=path)
        return self._read_market_csv(csv_path)

    def get_market_data_status(
        self,
        *,
        train_id: Optional[str] = None,
        path: Optional[str] = None,
    ) -> Dict[str, Any]:
        cfg = self.get_data_source_config()
        status: Dict[str, Any] = {
            "mode": str(cfg.get("mode", "deterministic") or "deterministic"),
            "source": str(cfg.get("source", "csv") or "csv"),
            "stale_threshold_minutes": float(cfg.get("stale_threshold_minutes", 5) or 5),
            "path": None,
            "exists": None,
            "last_bar_time": None,
        }
        if status["mode"].lower() != "deterministic":
            return status

        csv_path = self._resolve_market_data_path(train_id=train_id, explicit_path=path)
        status["path"] = str(csv_path)
        status["exists"] = csv_path.exists()
        if not csv_path.exists():
            return status
        df = self._read_market_csv(csv_path)
        last_ts = df["timestamp"].iloc[-1]
        status["last_bar_time"] = last_ts.isoformat() if hasattr(last_ts, "isoformat") else str(last_ts)
        return status

    def get_raw_data_range(self, start_dt, end_dt, clamp_end: bool = False):
        """Raw OHLCV bars per la finestra [start_dt, end_dt], da file locale.

        Sorgente unica: il CSV storico indicato da
        ``data_source_config.historical_path`` (IBKR MGC). Nessuna rete, nessuna
        chiave API, deterministico.

        Porta lo schema esteso — ``volume``, ``bar_count``, ``wap`` reali — che sullo
        spot non esisteva: XAU/USD è OTC e il suo ``volume`` valeva 0 costante.

        Fail-loud sulla copertura: se il file non copre la finestra richiesta si alza
        un errore invece di restituire un intervallo più corto. Un fetch parzialmente
        coperto che passa in silenzio addestra su meno dati del dichiarato ed è
        invisibile a valle.
        """
        import pandas as pd

        start = pd.to_datetime(start_dt, utc=True, errors="coerce")
        end = pd.to_datetime(end_dt, utc=True, errors="coerce")
        if pd.isna(start) or pd.isna(end):
            raise ValueError(f"start/end non validi: start={start_dt} end={end_dt}")
        if start > end:
            raise ValueError(f"start_dt deve essere <= end_dt (start={start} end={end})")

        # Sorgente per-asset se l'overlay l'ha dichiarata, altrimenti quella globale.
        # `historical_path` è UNICA per tutto il repo: senza questa preferenza ogni
        # asset non-gold fetcherebbe le barre di MGC sotto il proprio nome — la
        # stessa contaminazione che nel 2026-07-21 sporcò il primo run sp500.
        # gold non inietta la chiave (identità), e per gold_mgc i due path
        # coincidono: la preferenza è un no-op su entrambi. (2026-07-28)
        asset_path = self.config.get("data_manager.historical_csv", None)
        raw_path = asset_path or self._data_source_config.get("historical_path")
        if not raw_path:
            raise ValueError(
                "nessuna sorgente storica: né data_manager.historical_csv (overlay "
                "dell'asset) né data_source_config.historical_path "
                "(es. storage/data/gold_ibkr/mgc_1min_stitched.csv)")
        self.logger.info("Sorgente storica: %s (%s)", raw_path,
                         "overlay asset" if asset_path else "data_source_config")
        path = Path(raw_path)
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[1] / path
        if not path.exists():
            raise FileNotFoundError(f"Sorgente storica assente: {path}")

        df = pd.read_csv(path, low_memory=False)
        if "timestamp" not in df.columns:
            raise ValueError(f"Sorgente storica senza colonna timestamp: {path}")
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
        if df.empty:
            raise ValueError(f"Sorgente storica senza timestamp validi: {path}")

        have_from, have_to = df["timestamp"].iloc[0], df["timestamp"].iloc[-1]
        # LIVE top-up (2026-08-26): la coda del feed e' sempre qualche minuto
        # indietro rispetto a NOW; con clamp_end la finestra si chiude
        # sull'ultima barra DISPONIBILE (mai oltre). Default False: il guard
        # fail-loud per il training resta identico.
        if clamp_end and end > have_to:
            end = have_to
            if start > end:
                return df.iloc[0:0]
        if start < have_from or end > have_to:
            raise ValueError(
                f"Sorgente storica non copre la finestra richiesta.\n"
                f"  richiesto:   {start} -> {end}\n"
                f"  disponibile: {have_from} -> {have_to}\n"
                f"  file: {path}")

        out = df[(df["timestamp"] >= start) & (df["timestamp"] <= end)].reset_index(drop=True)
        if out.empty:
            raise ValueError(f"Nessuna barra fra {start} e {end} in {path}")
        return out

    def compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcola features tecniche su DataFrame esistente.
        
        Args:
            df: DataFrame con colonne OHLCV (timestamp, open, high, low, close, volume)
            
        Returns:
            DataFrame con features aggiunte (ma_5, ma_10, rsi, macd, bb_upper, ecc.)
            Aggiunge anche colonna 'in_warmup_period' (FIX-004)
            
        Note:
            - Non modifica df originale (copia interna)
            - Delega calcolo a FeatureEngineer
            - Non salva nulla su disco
        """
        if df is None or df.empty:
            warnings.warn("⚠️ DataFrame vuoto passato a compute_features()", UserWarning)
            return pd.DataFrame()
        
        if self.verbose:
            self.logger.info(f"🔧 Calcolo features su {len(df)} record...")
        
        # Copia per non modificare originale
        df_work = df.copy()
        
        # Delega a FeatureEngineer
        df_enriched = self.feature_engineer.calculate_all_features(df_work)
        
        # FIX-004: Marca warmup period (features instabili nelle prime N barre)
        df_enriched['in_warmup_period'] = False
        if len(df_enriched) > 0 and self.feature_warmup_bars > 0:
            warmup_end = min(self.feature_warmup_bars, len(df_enriched))
            if warmup_end > 0:
                df_enriched.loc[df_enriched.index[:warmup_end], 'in_warmup_period'] = True
        
        if self.verbose:
            new_cols = set(df_enriched.columns) - set(df.columns)
            self.logger.info(f"✅ Aggiunte {len(new_cols)} feature: {sorted(list(new_cols))[:10]}...")
            self.logger.info(f"   ⚠️ Warmup period: prime {self.feature_warmup_bars} barre marcate")
        
        return df_enriched
    
    def compute_labels(self, df: pd.DataFrame, force_relabel: bool = False) -> pd.DataFrame:
        """
        Calcola labels min/max/pivot su DataFrame esistente.
        
        Args:
            df: DataFrame con colonne OHLCV + features
            force_relabel: Se True, ricalcola anche se labels già presenti
            
        Returns:
            DataFrame con labels aggiunte (is_min, is_max, label_hard, soft_weight_min, ecc.)
            
        Note:
            - Non modifica df originale
            - Delega calcolo a LabellingManager
            - Non salva nulla su disco
        """
        if df is None or df.empty:
            warnings.warn("⚠️ DataFrame vuoto passato a compute_labels()", UserWarning)
            return pd.DataFrame()
        
        if self.verbose:
            self.logger.info(f"🏷️ Calcolo labels su {len(df)} record...")
        
        # Copia per non modificare originale
        df_work = df.copy()
        
        # Delega a LabellingManager
        df_labeled = self.labeler.calculate_all_labels_and_sequences(
            df_work,
            force_relabel=force_relabel
        )
        
        # ✅ V2.0: Add binary direction target (LSTM)
        # Genera: pivot_direction_binary (1=MIN, 0=MAX), pivot_within_N
        lookahead_bars = self.config.get('models.lstm_multitask.pivot_lookahead_bars', 30)
        pivot_within_mode = self.config.get('models.lstm_multitask.pivot_within_mode', 'exp')
        pivot_within_tau_bars = self.config.get('models.lstm_multitask.pivot_within_tau_bars', None)
        df_labeled = self.labeler.add_ml_direction_targets(
            df_labeled,
            lookahead_bars=lookahead_bars,
            add_soft_probs=False,  # V2.0: Binary direction, no one-hot
            pivot_within_mode=pivot_within_mode,
            pivot_within_tau_bars=pivot_within_tau_bars
        )
        
        if self.verbose:
            n_min = df_labeled.get('is_min', pd.Series([0])).sum()
            n_max = df_labeled.get('is_max', pd.Series([0])).sum()
            n_pivot_within = df_labeled.get('pivot_within_N', pd.Series([0])).sum()
            self.logger.info(f"✅ Labels calcolati: {n_min} MIN, {n_max} MAX")
            self.logger.info(f"✅ ML targets: {n_pivot_within} bars con pivot entro {lookahead_bars} bars")
        
        return df_labeled
    
    def merge_all(self, df: pd.DataFrame, force_relabel: bool = False) -> pd.DataFrame:
        """
        Pipeline completa: calcola features + labels in un solo step.
        
        Args:
            df: DataFrame raw con OHLCV
            force_relabel: Se True, ricalcola labels anche se già presenti
            
        Returns:
            DataFrame completo: raw + features + labels
            
        Note:
            - Equivalente a compute_features() seguito da compute_labels()
            - Utile per processamento rapido end-to-end
        """
        if df is None or df.empty:
            return pd.DataFrame()
        
        if self.verbose:
            self.logger.info(f"⚡ Pipeline completa su {len(df)} record...")
        
        # Step 1: Features
        df_with_features = self.compute_features(df)
        
        # Step 2: Labels
        df_complete = self.compute_labels(df_with_features, force_relabel=force_relabel)
        
        if self.verbose:
            self.logger.info(f"✅ Pipeline completa: {len(df_complete.columns)} colonne totali")
        
        return df_complete
    
    # ==========================================

    def validate_raw_data(self, df: pd.DataFrame) -> Tuple[bool, str]:
        """
        Valida DataFrame raw OHLCV.
        
        Args:
            df: DataFrame da validare
            
        Returns:
            (is_valid, error_message)
        """
        if df is None or df.empty:
            return False, "DataFrame vuoto"
        
        required_cols = ['timestamp', 'open', 'high', 'low', 'close']
        missing = [col for col in required_cols if col not in df.columns]
        if missing:
            return False, f"Colonne mancanti: {missing}"
        
        # Verifica timestamp ordinato
        if not df['timestamp'].is_monotonic_increasing:
            return False, "Timestamp non ordinato cronologicamente"
        
        # Verifica valori numerici
        for col in ['open', 'high', 'low', 'close']:
            if not pd.api.types.is_numeric_dtype(df[col]):
                return False, f"Colonna {col} non numerica"
        
        return True, "OK"
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Ritorna statistiche configurazione DataManager.
        """
        return {
            'symbol': self.symbol,
            'interval': self.interval,
            'fetch_days': self.fetch_days,
            'timezone': self.timezone,
            'api_configured': bool(self.api_key and len(self.api_key) >= 10),
            'feature_engineer': self.feature_engineer.__class__.__name__,
            'labeler': self.labeler.__class__.__name__
        }


# ==========================================
# FUNZIONI DI UTILITÀ STANDALONE
# ==========================================

def normalize_timezone(df: pd.DataFrame, tz_name: str = "Europe/Zurich") -> pd.DataFrame:
    """
    Normalizza timezone di DataFrame con colonna timestamp.
    
    Args:
        df: DataFrame con colonna 'timestamp'
        tz_name: Nome timezone target
        
    Returns:
        DataFrame con timestamp normalizzato
    """
    if 'timestamp' not in df.columns:
        return df
    
    df = df.copy()
    tz = pytz.timezone(tz_name)
    
    if df['timestamp'].dt.tz is None:
        df['timestamp'] = df['timestamp'].dt.tz_localize(tz)
    else:
        df['timestamp'] = df['timestamp'].dt.tz_convert(tz)
    
    return df


def validate_ohlcv(df: pd.DataFrame) -> bool:
    """
    Valida integrità OHLCV (High >= Low, Close tra High/Low, ecc.)
    
    Args:
        df: DataFrame OHLCV
        
    Returns:
        True se valido, False altrimenti
    """
    if df is None or df.empty:
        return False
    
    required = ['open', 'high', 'low', 'close']
    if not all(col in df.columns for col in required):
        return False
    
    # High >= Low
    if (df['high'] < df['low']).any():
        return False
    
    # Close tra High e Low
    if ((df['close'] > df['high']) | (df['close'] < df['low'])).any():
        return False
    
    return True
