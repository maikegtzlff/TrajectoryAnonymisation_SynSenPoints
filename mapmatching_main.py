import os
import pandas as pd

from mapmatch_utils import process_single_file, clean_track_dict

input_folder = "/home/ubuntu/Ranui_gps_input"
output_folder = "/home/ubuntu/mapmatching/output"

import os
csv_files = [f for f in os.listdir(input_folder) if f.endswith(".csv")]

for file in csv_files:
    path = os.path.join(input_folder, file)
    try:
        process_single_file(path, output_folder)
    except Exception as e:
        print(f"Error processing {file}: {e}")
