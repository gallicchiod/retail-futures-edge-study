"""
Determinism utils - Funzioni per garantire determinismo nei modelli ML
Usato per assicurare riproducibilità dei risultati, evitando variazioni randomiche
"""
import os
import random
import logging
import numpy as np

logger = logging.getLogger(__name__)

def set_global_seeds(seed=42, tf_deterministic=True, cudnn_deterministic=True, python_hash_seed=True):
    """
    Imposta tutti i seed per rendere il training deterministico:
    - Python random
    - NumPy random
    - Environment vars
    - TensorFlow (opzionale)
    - PyTorch (opzionale)
    
    Args:
        seed (int): seed globale
        tf_deterministic (bool): se True, imposta TensorFlow deterministico
        cudnn_deterministic (bool): se True, imposta cudnn deterministico per PyTorch
        python_hash_seed (bool): se True, imposta PYTHONHASHSEED=0
    """
    # Python built-in random
    random.seed(seed)
    
    # NumPy random
    np.random.seed(seed)
    
    # DETERMINISMO (2026-08-17): queste env venivano SCRITTE qui, cioe' dopo
    # l'avvio dell'interprete e dopo l'init di OpenMP/oneDNN: no-op decorativi
    # che davano falsa sicurezza (PYTHONHASHSEED lo legge solo l'interprete
    # all'avvio; i pool di thread esistono gia'). Ora si VERIFICA soltanto.
    import sys as _sys
    if python_hash_seed and _sys.flags.hash_randomization:
        raise RuntimeError(
            "PYTHONHASHSEED non attivo all'avvio dell'interprete: il processo "
            "non e' riproducibile (gold_train.py si ri-esegue da solo)")
    if os.environ.get('OMP_NUM_THREADS') != '1':
        raise RuntimeError(
            f"OMP_NUM_THREADS={os.environ.get('OMP_NUM_THREADS')!r} != '1' "
            f"all'avvio del processo: training non riproducibile")
    
    # TensorFlow (DISABILITATO - rallenta GBM sweep inutilmente)
    # if tf_deterministic:
    #     try:
    #         import tensorflow as tf
    #         tf.random.set_seed(seed)
    #         
    #         # TensorFlow 2.x deterministic ops
    #         os.environ['TF_DETERMINISTIC_OPS'] = '1'
    #         os.environ['TF_CUDNN_DETERMINISTIC'] = '1'
    #         
    #         # Se disponibile, imposta deterministic execution
    #         if hasattr(tf, 'config') and hasattr(tf.config, 'experimental'):
    #             tf.config.experimental.enable_op_determinism()
    #         
    #         logger.info("✅ TensorFlow seed impostato")
    #     except ImportError:
    #         logger.info("⚠️ TensorFlow non trovato")
    
    # PyTorch (solo se importabile)
    if cudnn_deterministic:
        try:
            import torch
            torch.manual_seed(seed)
            torch.cuda.manual_seed(seed)
            torch.cuda.manual_seed_all(seed)
            torch.backends.cudnn.deterministic = True
            torch.backends.cudnn.benchmark = False
            logger.info("✅ PyTorch seed impostato")
        except ImportError:
            logger.info("⚠️ PyTorch non trovato")
    
    # Messaggi informativi
    logger.info(f"🔒 Determinismo globale attivato con seed={seed}")


def setup_multiprocessing(method='spawn', force=True):
    """
    Configura multiprocessing per garantire determinismo.
    
    Args:
        method (str): Metodo di avvio dei processi ('spawn', 'fork', 'forkserver')
                      'spawn' è il più deterministico ma più lento
        force (bool): Se forzare l'impostazione
    """
    import multiprocessing as mp
    try:
        mp.set_start_method(method, force=force)
        logger.info(f"✅ Multiprocessing impostato a {method}")
    except RuntimeError as e:
        logger.warning(f"⚠️ Errore impostazione multiprocessing: {e}")
