import os
import git
import shutil

def clone_repo(repo_url, temp_folder, scan_id):
    """
    Clones a GitHub repository to a temporary directory.
    Returns the path to the cloned directory.
    """
    clone_path = os.path.join(temp_folder, scan_id)
    
    # Remove if exists (shouldn't happen with unique IDs but safety first)
    if os.path.exists(clone_path):
        shutil.rmtree(clone_path)
        
    os.makedirs(clone_path, exist_ok=True)
    
    try:
        git.Repo.clone_from(repo_url, clone_path)
        return clone_path
    except Exception as e:
        # Cleanup on failure
        if os.path.exists(clone_path):
            shutil.rmtree(clone_path)
        raise Exception(f"Failed to clone repository: {str(e)}")
