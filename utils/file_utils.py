import os
import zipfile
import shutil
from werkzeug.utils import secure_filename

def handle_upload(file, upload_folder, temp_folder, scan_id):
    """
    Saves the uploaded file, extracts if it's a zip, and returns the path to the directory to scan.
    """
    filename = secure_filename(file.filename)
    file_path = os.path.join(upload_folder, filename)
    file.save(file_path)

    extract_path = os.path.join(temp_folder, scan_id)
    os.makedirs(extract_path, exist_ok=True)

    if filename.endswith('.zip'):
        with zipfile.ZipFile(file_path, 'r') as zip_ref:
            zip_ref.extractall(extract_path)
        # Check if the zip contained a single top-level folder
        items = os.listdir(extract_path)
        if len(items) == 1 and os.path.isdir(os.path.join(extract_path, items[0])):
            return os.path.join(extract_path, items[0])
        return extract_path
    else:
        # If it's a single file upload (which user requirements say "folders", but web uploads are usually zips for folders)
        # We might move it to the temp folder
        shutil.move(file_path, os.path.join(extract_path, filename))
        return extract_path

def cleanup_temp(path):
    """
    Removes the temporary directory.
    """
    if os.path.exists(path):
        shutil.rmtree(path)
