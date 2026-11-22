"""
Config Manager per Gold Prediction System
Gestisce la configurazione globale del sistema
"""

import json
import os
from typing import Any, Dict, Optional
import logging

class ConfigManager:
    """Gestore centralizzato della configurazione del sistema"""
    
    def __init__(self, config_path: str = "config/global_config.json"):
        """
        Inizializza il ConfigManager.
        
        Args:
            config_path: Percorso del file di configurazione (default: config/global_config.json)
        """
        self.config_path = config_path
        # Initialize logger to prevent AttributeError
        self.logger = logging.getLogger(__name__)
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
            self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """
        Carica la configurazione dal file JSON.
        
        Returns:
            Dict con la configurazione
        """
        if not os.path.exists(self.config_path):
            # Fallback to default config path if custom path doesn't exist
            default_path = "config/global_config.json"
            if os.path.exists(default_path):
                print(f"⚠️  Config file {self.config_path} not found. Using {default_path}")
                self.config_path = default_path
            else:
                # Se anche il default non esiste, errore
                if self.config_path not in (None, "", "config/global_config.json"):
                    print(f"⚠️  Config file {self.config_path} not found. Using empty config.")
                    return {}
                else:
                    raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            return config
        except json.JSONDecodeError as e:
            print(f"❌ Error parsing JSON in {self.config_path}: {e}")
            # Nessun fallback - config/global_config.json è l'UNICO file config
            if self.config_path not in (None, "", "config/global_config.json"):
                print(f"⚠️  Using empty config due to parse error")
                return {}
            raise
    
    def load_config(self) -> None:
        """Carica la configurazione dal file JSON"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    try:
                        self.config = json.load(f)
                    except Exception as je:
                        # Per i test vogliamo propagare errore JSON non valido
                        raise ValueError(f"Invalid JSON in {self.config_path}: {je}")
                self.logger.info(f"Configurazione caricata da {self.config_path}")
            else:
                # Se un percorso custom esplicito è stato passato e non esiste, i test si aspettano un errore
                if self.config_path not in (None, "", "config/global_config.json"):
                    raise FileNotFoundError(f"Config file not found: {self.config_path}")
                self.logger.warning(f"File configurazione non trovato: {self.config_path}")
                self.create_default_config()
            # Ensure certain top-level sections exist for backward compatibility
            self._ensure_default_sections()
            # Load environment variable overrides
            self._load_env_overrides()
            # Crea una copia di backup in memoria per reset_to_backup()
            try:
                import copy as _copy
                self._backup_config = _copy.deepcopy(self.config)
            except Exception:
                self._backup_config = dict(self.config)
        except Exception as e:
            # Se il path è custom (non quello di default), propaga l'errore ai test
            if self.config_path not in (None, "", "config/global_config.json"):
                self.logger.error(f"Errore nel caricamento configurazione (custom path): {e}")
                raise
            # Altrimenti fallback a default per runtime normale
            self.logger.error(f"Errore nel caricamento configurazione: {e}")
            self.create_default_config()
            try:
                import copy as _copy
                self._backup_config = _copy.deepcopy(self.config)
            except Exception:
                self._backup_config = dict(self.config)
    
    def _load_env_overrides(self) -> None:
        """Load configuration overrides from environment variables"""
        try:
            # Override Telegram credentials from environment
            if 'notifications' not in self.config:
                self.config['notifications'] = {}
            if 'telegram' not in self.config['notifications']:
                self.config['notifications']['telegram'] = {}
            
            # Read from environment with fallback to config values
            telegram_config = self.config['notifications']['telegram']
            
            # Only override if environment variable exists
            bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')
            if bot_token:
                telegram_config['bot_token'] = bot_token
            
            chat_id = os.environ.get('TELEGRAM_CHAT_ID')
            if chat_id:
                telegram_config['chat_id'] = chat_id
            
            self.logger.debug("Environment overrides applied")
        except Exception as e:
            self.logger.warning(f"Failed to load environment overrides: {e}")
    
    def update_config_safe(self, updates: Dict[str, Any], source: str = "unknown") -> bool:
        """Apply config updates with backup, verify, rollback support.
        
        Args:
            updates: Dict with nested config updates (e.g., {'labelling': {'multiscale': {'sensitivity': 2.5}}})
            source: Source identifier (e.g., 'label_sweep', 'gbm_post_sweep')
        
        Returns:
            bool: True if successful, False otherwise
        """
        from datetime import datetime
        import copy
        
        # 1. BACKUP current config
        backup_file = f"{self.config_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        try:
            with open(self.config_path, 'r') as f:
                backup_content = f.read()
            with open(backup_file, 'w') as f:
                f.write(backup_content)
        except Exception as e:
            self.logger.error(f"Failed to create backup: {e}")
            return False
        
        # 2. APPLY updates (deep merge)
        original_config = copy.deepcopy(self.config)
        try:
            self._deep_merge(self.config, updates)
        except Exception as e:
            self.logger.error(f"Failed to merge updates: {e}")
            self.config = original_config
            return False
        
        # 3. SAVE to disk
        try:
            with open(self.config_path, 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to write config: {e}")
            self.config = original_config
            # Restore from backup
            with open(backup_file, 'r') as f:
                backup_data = json.load(f)
            with open(self.config_path, 'w') as f:
                json.dump(backup_data, f, indent=2)
            return False
        
        # 4. VERIFY by re-reading
        try:
            with open(self.config_path, 'r') as f:
                verified_config = json.load(f)
            
            # Check key values match
            if not self._verify_updates(verified_config, updates):
                self.logger.error("Config verification failed - values don't match")
                # Rollback
                self.config = original_config
                with open(backup_file, 'r') as f:
                    backup_data = json.load(f)
                with open(self.config_path, 'w') as f:
                    json.dump(backup_data, f, indent=2)
                return False
            
            # Update in-memory config
            self.config = verified_config
            
        except Exception as e:
            self.logger.error(f"Verification failed: {e}")
            return False
        
        # 5. LOG to history
        self._log_config_history(updates, source, backup_file)
        
        # Clean old backups (keep last 5)
        self._cleanup_old_backups()
        
        self.logger.info(f"✅ Config updated successfully from {source}")
        return True
    
    def _deep_merge(self, target: Dict, source: Dict) -> None:
        """Deep merge source into target dict."""
        for key, value in source.items():
            if key in target and isinstance(target[key], dict) and isinstance(value, dict):
                self._deep_merge(target[key], value)
            else:
                target[key] = value
    
    def _verify_updates(self, config: Dict, updates: Dict) -> bool:
        """Verify that updates were correctly applied."""
        def check_nested(cfg, upd):
            for key, value in upd.items():
                if key not in cfg:
                    return False
                if isinstance(value, dict):
                    if not isinstance(cfg[key], dict):
                        return False
                    if not check_nested(cfg[key], value):
                        return False
                else:
                    # Allow small float differences
                    if isinstance(value, float) and isinstance(cfg[key], (int, float)):
                        if abs(float(cfg[key]) - value) > 1e-6:
                            return False
                    elif cfg[key] != value:
                        return False
            return True
        
        return check_nested(config, updates)
    
    def _log_config_history(self, updates: Dict, source: str, backup_file: str) -> None:
        """Log config change to history file."""
        from datetime import datetime
        
        history_file = "config/config_history.json"
        history = []
        
        # Load existing history
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r') as f:
                    history = json.load(f)
            except Exception:
                history = []
        
        # Add new entry
        history.append({
            'timestamp': datetime.now().isoformat(),
            'source': source,
            'updates': updates,
            'backup_file': backup_file
        })
        
        # Save history (keep last 50 entries)
        try:
            with open(history_file, 'w') as f:
                json.dump(history[-50:], f, indent=2)
        except Exception as e:
            self.logger.warning(f"Failed to log config history: {e}")
    
    def _cleanup_old_backups(self) -> None:
        """Keep only last 5 backup files."""
        import glob
        backup_pattern = f"{self.config_path}.backup_*"
        backups = sorted(glob.glob(backup_pattern))
        
        # Remove old backups
        for old_backup in backups[:-5]:
            try:
                os.remove(old_backup)
            except Exception:
                pass
    
    def create_default_config(self) -> None:
        """Crea una configurazione di default"""
        self.config = {
            "caching": {
                "enable": True,
                "cache_dir": "models/cache"
            },
            "api": {
                "twelvedata_api_key": "",
                "base_url": "https://api.twelvedata.com",
                "symbols": ["XAU/USD", "GOLD/USD", "GC=F"],
                "interval": "1min",
                "rate_limit": 8
            },
            "labelling": {
                "mode": "sg_atr",
                "window_size": 90,
                "peak_prominence": 2.0,
                "min_peak_distance": 15,
                "min_bars_between_pivots": 40,
                "atr_period": 10,
                "atr_multiplier": 4.0,
                "savgol_window": 7,
                "savgol_poly": 2,
                "adaptive_min_swing_atr": 1.2,
                "confirm_alpha": 0.4,
                "enable_savgol": True,
                "enable_refinement": True,
                "enable_adaptive_extrema": True
            },
            "backtest": {
                "commission_pct": 0.0002,
                "slippage_pct": 0.0001,
                "allow_short": True,
                "enter_on": "next_open",
                "exit_on": "next_close",
                "exit_policy": "opposite_or_tp_sl",
                "stop_loss_pct": None,
                "take_profit_pct": None,
                "time_stop_bars": None,
                "intrabar_priority": "stop_first",
                "mark_to_market": True,
                "force_close_last": True,
                "position_size": 1.0,
                "enrich_on_update": True,
                "post_reopen_mask_bars": 3
            },
            "data": {
                "csv_file": "data/gold_data.csv",
                "backup_path": "backup/",
                "retention_days": 30,
                "validation_enabled": True,
                "session_boundary_minutes": 90,
                "normalize_on_start": True,
                "normalize_lookback_minutes": 10080,
                "small_gap_fill_max_minutes": 5
            },
            "data_manager": {
                "csv_file": "data/gold_data.csv",
                "fetch_days": 60,
                "api_key_twelvedata": "",
                "auto_update_enabled": False,
                "auto_update_minutes": 5
            },
            "models": {
                "autoload": True,
                "train_on_start": False,
                "lstm": {
                    "sequence_length": 60,
                    "batch_size": 32,
                    "epochs": 100,
                    "validation_split": 0.2
                },
                "gbm": {
                    "n_estimators": 100,
                    "max_depth": 6,
                    "learning_rate": 0.1,
                    "random_state": 42
                },
                "gbm": {
                    "n_estimators": 150,
                    "max_depth": 8,
                    "learning_rate": 0.05,
                    "random_state": 42
                },
                "features": {
                    "ma_periods": [5, 10, 20, 50],
                    "rsi_period": 14,
                    "bollinger_period": 20,
                    "bollinger_std": 2.0,
                    "macd_fast": 12,
                    "macd_slow": 26,
                    "macd_signal": 9
                }
            },
            # Nuove sezioni per orchestrazione finale e flags LSTM/GBM (backward-compatible)
            "final": {
                # Valori: "GBM_ONLY" | "SERIE" | "PARALLELO"
                # Default viene inferito a runtime (vedi get_effective_final_mode)
                "mode": None,
                # Usato solo in PARALLELO: "gbm_light" | "logistic"
                "meta_learner": "gbm_light"
            },
            "features": {
                # SERIE: abilita iniezione feature LSTM nel core
                # Default coerente con stato attuale: True (stacking abilitato)
                "include_lstm_scores_in_core": True,
                # PARALLELO: abilita invio output LSTM grezzi al final
                "include_lstm_scores_in_final": False,
                # Opzionale: embedding compresso dall'LSTM (non attivo di default)
                "include_lstm_embedding": False,
                "embed_dim": 8
            },
            "guards": {
                "require_pf_gain_pct": 10,
                "max_dd_worsening_pct": 10,
                "consistency_windows_pct": 70
            },
            "predictions": {
                "accuracy_thresholds": [0.5, 1.0, 2.0],
                "confidence_threshold": 0.7,
                "weight_lstm": 0.0,
                "weight_gbm": 1.0,
                "signals": {
                    "buy_threshold": 0.35,
                    "sell_threshold": 0.35
                }
            },
            "web": {
                "port": 8050,
                "debug": True,
                "host": "127.0.0.1"
            },
            "logging": {
                "level": "INFO",
                "file": "logs/gold_prediction.log",
                "max_size": "10MB",
                "backup_count": 5
            }
        }
        self.save_config()

    def _ensure_default_sections(self) -> None:
        """Unifica sezioni dati: migra data_manager -> data, poi rimuove data_manager."""
        try:
            # Migration step: se esiste data_manager, migra le sue chiavi in data
            if 'data_manager' in self.config:
                # Ensure data section exists
                if 'data' not in self.config:
                    self.config['data'] = {}
                
                # Migrate keys from data_manager to data (data_manager takes precedence for existing keys)
                for key, value in self.config['data_manager'].items():
                    self.config['data'][key] = value
                # Mantieni data_manager per compatibilità con i test (non rimuovere)
                print("ConfigManager: Migrated data_manager keys to data section")
            
            # Ensure data section has sensible defaults
            if 'data' not in self.config:
                self.config['data'] = {}
            
            # Backfill missing keys with defaults
            data_defaults = {
                "csv_file": "data/gold_data.csv",
                "backup_path": "backup/",
                "retention_days": 30,
                "validation_enabled": True,
                "session_boundary_minutes": 90,
                "normalize_on_start": True,
                "normalize_lookback_minutes": 10080,
                "small_gap_fill_max_minutes": 5,
                "fetch_days": 60,
                "api_key_twelvedata": "",
                "auto_update_enabled": False,
                "auto_update_minutes": 5
            }
            
            for key, default_value in data_defaults.items():
                if key not in self.config['data']:
                    self.config['data'][key] = default_value

            # Sezioni orchestrazione finale e flags feature (backward-compatible)
            # Inserisci solo chiavi mancanti per non rompere config esistente
            if 'final' not in self.config:
                self.config['final'] = {}
            final_defaults = {
                'mode': None,  # inferito a runtime
                'meta_learner': 'gbm_light'
            }
            for k, v in final_defaults.items():
                self.config['final'].setdefault(k, v)

            if 'features' not in self.config:
                self.config['features'] = {}
            feats_defaults = {
                'include_lstm_scores_in_core': True,
                'include_lstm_scores_in_final': False,
                'include_lstm_embedding': False,
                'embed_dim': 8
            }
            for k, v in feats_defaults.items():
                self.config['features'].setdefault(k, v)

            if 'guards' not in self.config:
                self.config['guards'] = {}
            guards_defaults = {
                'require_pf_gain_pct': 10,
                'max_dd_worsening_pct': 10,
                'consistency_windows_pct': 70
            }
            for k, v in guards_defaults.items():
                self.config['guards'].setdefault(k, v)
                    
        except Exception:
            pass
    
    def save_config(self):
        """Salva config su disco."""
        try:
            with open(self.config_path, 'w') as f:
                json.dump(self.config, f, indent=2)
            if hasattr(self, 'logger'):
                self.logger.info(f"Configurazione salvata in {self.config_path}")
        except Exception as e:
            if hasattr(self, 'logger'):
                self.logger.error(f"Errore nel salvataggio configurazione: {e}")
            else:
                print(f"Errore salvataggio config: {e}")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Ottiene un valore dalla configurazione usando dot notation
        
        Args:
            key: Chiave in formato "section.subsection.key"
            default: Valore di default se la chiave non esiste
            
        Returns:
            Valore della configurazione
        """
        try:
            keys = key.split('.')
            value = self.config
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any, save: bool = True) -> None:
        """
        Imposta un valore nella configurazione usando dot notation
        
        Args:
            key: Chiave in formato "section.subsection.key"
            value: Valore da impostare
        """
        try:
            keys = key.split('.')
            config = self.config
            for k in keys[:-1]:
                if k not in config:
                    config[k] = {}
                config = config[k]
            config[keys[-1]] = value
            # Trigger callbacks se la chiave è sotto features.
            try:
                if keys and keys[0] == 'features':
                    for cb in self._feature_change_callbacks:
                        try:
                            cb(key, value)
                        except Exception:
                            pass
            except Exception:
                pass
            if save:
                self.save_config()
        except Exception as e:
            if hasattr(self, 'logger'):
                self.logger.error(f"Errore nell'impostazione {key}: {e}")
            else:
                print(f"Errore set config {key}: {e}")
    
    def validate_config(self) -> bool:
        """
        Valida la configurazione per campi obbligatori
        
        Returns:
            True se la configurazione è valida
        """
        required_keys = [
            "api.symbols",
            "data.csv_file",
            "models.lstm.sequence_length",
            "models.gbm.n_estimators"
        ]
        
        for key in required_keys:
            if self.get(key) is None:
                self.logger.error(f"Campo obbligatorio mancante: {key}")
                return False
        
        return True
    
    def get_api_config(self) -> Dict[str, Any]:
        """Ottiene la configurazione API"""
        return self.get("api", {})
    
    def get_model_config(self, model_name: str) -> Dict[str, Any]:
        """
        Ottiene la configurazione per un modello specifico
        
        Args:
            model_name: Nome del modello (lstm, gbm, features)
            
        Returns:
            Configurazione del modello
        """
        return self.get(f"models.{model_name}", {})
    
    def get_web_config(self) -> Dict[str, Any]:
        """Ottiene la configurazione web"""
        return self.get("web", {})
    
    def get_config(self) -> Dict[str, Any]:
        """
        Ottiene l'intera configurazione
        
        Returns:
            Dizionario con tutta la configurazione
        """
        return self.config.copy()

    # ====== API aggiuntive per compatibilità test ======
    def get_section(self, section: str) -> Dict[str, Any]:
        """Ritorna un'intera sezione della config (non mutabile)."""
        try:
            val = self.config.get(section, {})
            return val if isinstance(val, dict) else {}
        except Exception:
            return {}

    def get_all(self) -> Dict[str, Any]:
        """Ritorna l'intera configurazione (shallow copy)."""
        return dict(self.config)

    def update_section(self, section: str, updates: Dict[str, Any], save: bool = True) -> None:
        """Aggiorna una sezione con i valori forniti, preservando le chiavi esistenti."""
        try:
            if section not in self.config or not isinstance(self.config.get(section), dict):
                self.config[section] = {}
            def deep_update(base, upd):
                for k, v in upd.items():
                    if isinstance(v, dict) and isinstance(base.get(k), dict):
                        deep_update(base[k], v)
                    else:
                        base[k] = v
            deep_update(self.config[section], updates or {})
            # Trigger callbacks sezione features
            if section == 'features':
                try:
                    for k, v in (updates or {}).items():
                        path = f"features.{k}"
                        for cb in self._feature_change_callbacks:
                            try:
                                cb(path, v)
                            except Exception:
                                pass
                except Exception:
                    pass
            if save:
                self.save_config()
        except Exception as e:
            self.logger.error(f"Errore update_section {section}: {e}")
            raise

    def _get_path_and_key(self, path: str):
        parts = path.split('.') if path else []
        ref = self.config
        for p in parts[:-1]:
            if p not in ref or not isinstance(ref[p], dict):
                ref[p] = {}
            ref = ref[p]
        return ref, parts[-1] if parts else None

    def add_to_list(self, path: str, item: Any, save: bool = True) -> None:
        """Aggiunge un elemento a una lista puntata dalla chiave dot-notation."""
        ref, last = self._get_path_and_key(path)
        if last is None:
            raise ValueError("Path non valido")
        cur = ref.get(last)
        if cur is None:
            cur = []
        if not isinstance(cur, list):
            raise ValueError("Operazione lista su valore non-list")
        if item not in cur:
            cur.append(item)
        ref[last] = cur
        if save:
            self.save_config()

    def remove_from_list(self, path: str, item: Any, save: bool = True) -> None:
        """Rimuove un elemento da una lista puntata dalla chiave dot-notation."""
        ref, last = self._get_path_and_key(path)
        if last is None:
            raise ValueError("Path non valido")
        cur = ref.get(last)
        if not isinstance(cur, list):
            raise ValueError("Operazione lista su valore non-list")
        try:
            while item in cur:
                cur.remove(item)
        except ValueError:
            pass
        ref[last] = cur
        if save:
            self.save_config()

    def validate_required_fields(self, required: list) -> list:
        """Ritorna l'elenco dei path mancanti fra quelli richiesti."""
        missing = []
        for key in required or []:
            if self.get(key, None) is None:
                missing.append(key)
        return missing

    def reset_to_backup(self) -> None:
        """Ripristina lo snapshot di backup in memoria (senza toccare il file se non richiesto)."""
        try:
            if hasattr(self, '_backup_config') and isinstance(self._backup_config, dict):
                self.config = json.loads(json.dumps(self._backup_config))  # deep copy via JSON per sicurezza
            else:
                self.logger.warning("Nessun backup in memoria disponibile")
            # Non forzare salvataggio su disco a meno che non sia desiderato esplicitamente
        except Exception as e:
            self.logger.error(f"Errore reset_to_backup: {e}")

    def __str__(self) -> str:
        try:
            return json.dumps(self.config, indent=2, ensure_ascii=False)
        except Exception:
            return str(self.config)

    def __repr__(self) -> str:
        return f"<ConfigManager path={self.config_path}>"

    # ---- Callback registration ----
    def register_feature_change_callback(self, callback) -> None:
        """Registra un callback invocato quando una chiave sotto 'features.' cambia.

        Il callback riceve (path, value).
        """
        if callback and callback not in self._feature_change_callbacks:
            self._feature_change_callbacks.append(callback)

# Modulo-level singleton per test che importano `config`
try:
    config = ConfigManager()
except Exception:
    # In ambienti di test con path assenti, crea con default
    config = ConfigManager()
    
    def update_config(self, new_config: Dict[str, Any]) -> None:
        """
        Aggiorna la configurazione con nuovi valori
        
        Args:
            new_config: Nuova configurazione da applicare
        """
        try:
            # Aggiorna solo le sezioni fornite, mantenendo le altre
            def deep_update(base_dict, update_dict):
                for key, value in update_dict.items():
                    if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                        deep_update(base_dict[key], value)
                    else:
                        base_dict[key] = value
            
            # Aggiorna la configurazione esistente
            if "models" not in self.config:
                self.config["models"] = {}
            
            if "lstm" in new_config:
                if "lstm" not in self.config["models"]:
                    self.config["models"]["lstm"] = {}
                deep_update(self.config["models"]["lstm"], new_config["lstm"])
            
            if "gbm" in new_config:
                if "gbm" not in self.config["models"]:
                    self.config["models"]["gbm"] = {}
                deep_update(self.config["models"]["gbm"], new_config["gbm"])
            
            if "gbm" in new_config:
                if "gbm" not in self.config["models"]:
                    self.config["models"]["gbm"] = {}
                deep_update(self.config["models"]["gbm"], new_config["gbm"])
            
            if "features" in new_config:
                if "features" not in self.config["models"]:
                    self.config["models"]["features"] = {}
                deep_update(self.config["models"]["features"], new_config["features"])

            # Consentire update diretto delle nuove sezioni di alto livello
            if "final" in new_config:
                if "final" not in self.config:
                    self.config["final"] = {}
                deep_update(self.config["final"], new_config["final"])
            if "features" in new_config and isinstance(new_config.get("features"), dict):
                # Se new_config.features era inteso come sezione top-level, aggiorna anche quella
                for k, v in new_config["features"].items():
                    if k in ["include_lstm_scores_in_core","include_lstm_scores_in_final","include_lstm_embedding","embed_dim"]:
                        self.config.setdefault('features', {})[k] = v
            if "guards" in new_config:
                if "guards" not in self.config:
                    self.config["guards"] = {}
                deep_update(self.config["guards"], new_config["guards"])
            
            # Salva la configurazione aggiornata
            self.save_config()
            self.logger.info("Configurazione aggiornata con successo")
            
        except Exception as e:
            self.logger.error(f"Errore nell'aggiornamento configurazione: {e}")
            raise

    # ===== Helper per orchestrazione finale (SERIE/PARALLELO/GBM_ONLY) =====
    def get_effective_final_mode(self) -> str:
        """
        Ritorna la modalità finale effettiva, inferendola se non impostata esplicitamente.
        Regole (backward-compatible):
        - Se final.mode è definito → usala
        - Altrimenti, se il core oggi riceve feature LSTM (stacking) → SERIE
        - Altrimenti → GBM_ONLY
        """
        try:
            mode = self.get('final.mode')
            if mode:
                return mode
            # Inferenza: considera stacking LSTM come proxy
            stacking_enabled = True
            try:
                stacking_cfg = self.get('models.lstm_stacking', {}) or {}
                stacking_enabled = stacking_cfg.get('enabled', True)
            except Exception:
                stacking_enabled = True
            include_in_core = self.get('features.include_lstm_scores_in_core', True)
            return 'SERIE' if (stacking_enabled and include_in_core) else 'GBM_ONLY'
        except Exception:
            return 'GBM_ONLY'

    def is_lstm_needed_for_core(self) -> bool:
        """True se, data la modalità, il core deve consumare feature LSTM."""
        mode = self.get_effective_final_mode()
        if mode == 'SERIE':
            return bool(self.get('features.include_lstm_scores_in_core', True))
        return False

    def is_lstm_needed_for_final(self) -> bool:
        """True se, data la modalità, il final deve ricevere output LSTM grezzi."""
        mode = self.get_effective_final_mode()
        if mode == 'PARALLELO':
            return bool(self.get('features.include_lstm_scores_in_final', False))
        return False
    
    def reset_to_defaults(self) -> None:
        """
        Ripristina la configurazione ai valori predefiniti
        """
        try:
            self.logger.info("Ripristino configurazione ai valori predefiniti")
            self.create_default_config()
            self.logger.info("Configurazione ripristinata con successo")
        except Exception as e:
            self.logger.error(f"Errore nel ripristino configurazione: {e}")
            raise