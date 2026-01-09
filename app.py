import os
import uuid
import threading
from flask import Flask, render_template, request, jsonify, send_file, url_for
from werkzeug.utils import secure_filename
from utils.file_utils import handle_upload, cleanup_temp
from utils.github_utils import clone_repo
from utils.scanner import scan_directory
from utils.sbom_generator import generate_sbom_json, generate_sbom_pdf

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['TEMP_FOLDER'] = 'temp'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max upload

# Ensure directories exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['TEMP_FOLDER'], exist_ok=True)

# In-memory store for scan results (in a real app, use a DB/Redis)
scan_results = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/scan', methods=['POST'])
def scan():
    scan_id = str(uuid.uuid4())
    scan_type = request.form.get('type') # 'upload' or 'github'
    
    target_dir = None
    
    try:
        if scan_type == 'upload':
            if 'file' not in request.files:
                return jsonify({'error': 'No file part'}), 400
            file = request.files['file']
            if file.filename == '':
                return jsonify({'error': 'No selected file'}), 400
                
            target_dir = handle_upload(file, app.config['UPLOAD_FOLDER'], app.config['TEMP_FOLDER'], scan_id)
            
        elif scan_type == 'github':
            repo_url = request.form.get('url')
            if not repo_url:
                return jsonify({'error': 'No URL provided'}), 400
                
            target_dir = clone_repo(repo_url, app.config['TEMP_FOLDER'], scan_id)
            
        else:
            return jsonify({'error': 'Invalid scan type'}), 400

        # Start scanning in background (or sync for now, then optimize)
        # For better UX with "Background Processing", we'll do it sync for simplicity 
        # but return a JSON that redirects to results, or use a thread if it takes long.
        # Given "Streaming, background processing" requirement, let's spawn a thread.
        
        scan_results[scan_id] = {'status': 'processing', 'data': None}
        
        thread = threading.Thread(target=process_scan, args=(scan_id, target_dir))
        thread.start()
        
        return jsonify({'scan_id': scan_id, 'status': 'processing'})

    except Exception as e:
        return jsonify({'error': str(e)}), 500

def process_scan(scan_id, target_dir):
    try:
        # 1. Scan
        inventory, metadata, dependency_tree = scan_directory(target_dir)
        
        # 2. Generate SBOMs
        json_path = generate_sbom_json(inventory, metadata, scan_id, app.config['TEMP_FOLDER'])
        pdf_path = generate_sbom_pdf(inventory, metadata, scan_id, app.config['TEMP_FOLDER'])
        
        scan_results[scan_id] = {
            'status': 'complete',
            'data': {
                'inventory': inventory,
                'metadata': metadata,
                'tree': dependency_tree,
                'json_url': f'/download/json/{scan_id}',
                'pdf_url': f'/download/pdf/{scan_id}'
            }
        }
    except Exception as e:
        print(f"Scan failed: {e}") # debug log
        scan_results[scan_id] = {'status': 'failed', 'error': str(e)}
    # Note: Cleanup should happen after download or via a cron, 
    # but for this demo we might keep it for a bit.

@app.route('/status/<scan_id>')
def status(scan_id):
    result = scan_results.get(scan_id)
    if not result:
        return jsonify({'error': 'Scan not found'}), 404
    return jsonify(result)

@app.route('/results/<scan_id>')
def results(scan_id):
    # This route renders the results page.
    # The frontend will fetch data via status or we pass it here if complete.
    return render_template('results.html', scan_id=scan_id)

@app.route('/download/<format_type>/<scan_id>')
def download_report(format_type, scan_id):
    # Serve the generated files
    filename = f"sbom_{scan_id}.{format_type}" # assuming standard naming in generator
    file_path = os.path.join(app.config['TEMP_FOLDER'], filename)
    
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True)
    else:
        return "File not found", 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)
