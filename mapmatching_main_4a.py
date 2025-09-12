import os
import pandas as pd

from mapmatch_utils_9Sep_4 import process_single_file, clean_track_dict

input_folder = "/home/ubuntu/user_input/folder_4a"
output_folder = "/home/ubuntu/user_output"


import os
parquet_files = [f for f in os.listdir(input_folder) if f.endswith(".parquet")]

error_rows = [] # list of error messages

for file in parquet_files:
    path = os.path.join(input_folder, file)
    try:
        process_single_file(path, output_folder)  
    except Exception as e:
        print(f"Error processing {file}: {e}")
        error_rows.append({"file": file, "error": str(e)})

error_df = pd.DataFrame(error_rows)
# Path to save the error log CSV
error_log_path = os.path.join(output_folder, "error_log.csv")

# Export the DataFrame
error_df.to_csv(error_log_path, index=False)

print(f"Error log saved to {error_log_path}")