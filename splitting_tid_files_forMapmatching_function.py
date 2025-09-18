#%%
import os
import shutil

#%%
def copy_missing_files(source_folder, mapmatched_folder, destination_folder, ext=".parquet"):
    """
    Copies files from source_folder to destination_folder whose suffixes (after 'tid_') 
    are missing in mapmatched_folder (files starting with 'mapmatched_all_').

    Parameters:
    - source_folder: path with original files
    - mapmatched_folder: path with map-matched files
    - destination_folder: path to copy missing files
    - ext: file extension of the source files (default: ".parquet")
    """

    # Ensure destination exists
    os.makedirs(destination_folder, exist_ok=True)

    # Get suffixes from source folder
    file_list = os.listdir(source_folder)
    suffixes = sorted({
        os.path.splitext(fname.split('tid_', 1)[1])[0]
        for fname in file_list
        if 'tid_' in fname
    })
    print(f"Total source suffixes: {len(suffixes)}")
    if suffixes:
        print("First source suffix:", suffixes[0])

    # Get suffixes from map-matched folder
    mm_file_list = os.listdir(mapmatched_folder)
    mm_suffixes = sorted([
        fname[len("mapmatched_all_"):-len(".csv")]
        for fname in mm_file_list
        if fname.startswith("mapmatched_all_") and fname.endswith(".csv")
    ])
    print(f"Mapmatched files: {len(mm_suffixes)}")
    if mm_suffixes:
        print("First mapmatched suffix:", mm_suffixes[0])

    # Compute missing ids
    missing_ids = sorted(set(suffixes) - set(mm_suffixes))
    print(f"Missing IDs: {len(missing_ids)}")
    print("First 5 missing IDs:", missing_ids[:5])

    # Copy missing files
    for fname in file_list:
        if 'tid_' in fname and fname.endswith(ext):
            suffix = os.path.splitext(fname.split('tid_', 1)[1])[0]
            if suffix in missing_ids:
                shutil.copy(
                    os.path.join(source_folder, fname),
                    os.path.join(destination_folder, fname)
                )

    print("Copying done!")

#%% 1: 832 tidsmissing
copy_missing_files(r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_1", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files\mapmatched_folder1\user_output", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_1a", 
                   ext=".parquet")

#%% 3: 922 tids missing
copy_missing_files(r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_3", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files\mapmatched_folder3\user_output", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_3a", 
                   ext=".parquet")

#%% 5: 808 misisng
copy_missing_files(r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_5", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files\mapmatched_folder5\user_output", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_5a", 
                   ext=".parquet")

#%% 6: 859 missing
copy_missing_files(r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_6", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files\mapmatched_folder6\user_output", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_6a", 
                   ext=".parquet")
#%% 7: 880 missing
copy_missing_files(r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_7", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files\mapmatched_folder7\user_output", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_7a", 
                   ext=".parquet")

#%% 2b 899 missing 
copy_missing_files(r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_2a", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files\mapmatched_folder2a\user_output", 
                   r"D:\paper2\Data\Output\cloaking_2sig_100150\missing_files_split\folder_2b", 
                   ext=".parquet")