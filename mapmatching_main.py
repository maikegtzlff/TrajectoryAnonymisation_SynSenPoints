import os
import pandas as pd

from mapmatch_utils_9Sep_1 import process_single_file, clean_track_dict

input_folder = "/home/ubuntu/user_input/traj_cloaked_annotated_tid"
output_folder = "/home/ubuntu/user_output"


import os
parquet_files = [f for f in os.listdir(input_folder) if f.endswith(".parquet")]

for file in parquet_files:
    path = os.path.join(input_folder, file)
    try:
        process_single_file(path, output_folder)  
    except Exception as e:
        print(f"Error processing {file}: {e}")
