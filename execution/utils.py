import json
import os
import pandas as pd

def save_json(data, filepath):
    """Saves data to a JSON file."""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_json(filepath):
    """Loads a JSON file."""
    if not os.path.exists(filepath):
        return None
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def normalize_data(data_list):
    """
    Basic normalization. 
    Ensure list of dicts.
    """
    if isinstance(data_list, dict):
        return [data_list]
    return data_list
