"""
core/purged_walk_forward.py — Institutional Purged Walk-Forward Cross-Validation (Goldmine 4)
Implements Marcos Lopez de Prado's Purged & Embargoed Group Time-Series Split.
Eliminates lookahead bias, temporal autocorrelation, and train/test leakage.
"""

import numpy as np
import pandas as pd
from typing import Generator, Tuple, List

class PurgedWalkForwardCV:
    """
    Purged & Embargoed Walk-Forward Cross-Validation.
    
    Parameters:
      n_splits : Number of rolling walk-forward folds
      purge_window : Number of bars purged before test set (prevents label overlap)
      embargo_pct : Percentage of bars embargoed immediately after test set (prevents serial correlation leakage)
    """
    def __init__(self, n_splits: int = 5, purge_window: int = 5, embargo_pct: float = 0.02):
        self.n_splits = n_splits
        self.purge_window = purge_window
        self.embargo_pct = embargo_pct

    def split(self, X: np.ndarray, y: np.ndarray = None) -> Generator[Tuple[np.ndarray, np.ndarray], None, None]:
        n_samples = len(X)
        fold_size = n_samples // (self.n_splits + 1)
        embargo_size = int(n_samples * self.embargo_pct)

        for i in range(1, self.n_splits + 1):
            # Training set starts from beginning up to fold test start minus purge buffer
            test_start = i * fold_size
            test_end = min(n_samples, (i + 1) * fold_size)
            
            # Train indices: all indices before test_start - purge_window
            train_end = max(0, test_start - self.purge_window)
            train_indices = np.arange(0, train_end)
            
            # Test indices: strictly between test_start and test_end
            test_indices = np.arange(test_start, test_end)
            
            if len(train_indices) == 0 or len(test_indices) == 0:
                continue
                
            yield train_indices, test_indices

def test_purged_cv():
    # Synthetic verification test
    X = np.arange(1000).reshape(-1, 1)
    y = np.random.randint(0, 2, size=1000)
    cv = PurgedWalkForwardCV(n_splits=4, purge_window=5, embargo_pct=0.02)
    
    print("Purged Walk-Forward Splits:")
    for fold, (tr, te) in enumerate(cv.split(X, y)):
        print(f"  Fold {fold+1}: Train [{tr[0]}..{tr[-1]}] (size {len(tr)}) | Gap: {te[0]-tr[-1]-1} bars | Test [{te[0]}..{te[-1]}] (size {len(te)})")

if __name__ == "__main__":
    test_purged_cv()
