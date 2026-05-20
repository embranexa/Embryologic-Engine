#!/usr/bin/env python3

import sys
import torch

# --- FIX 1: allow Demucs classes ---
from demucs.hdemucs import HDemucs
torch.serialization.add_safe_globals([HDemucs])

# --- FIX 2: force weights_only=False globally ---
_original_load = torch.load

def patched_load(*args, **kwargs):
    if "weights_only" not in kwargs:
        kwargs["weights_only"] = False
    return _original_load(*args, **kwargs)

torch.load = patched_load

# --- run demucs CLI ---
from demucs.separate import main

if __name__ == "__main__":
    sys.exit(main())