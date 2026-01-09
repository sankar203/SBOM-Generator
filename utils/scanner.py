import os
import json
import re

def scan_directory(directory_path):
    """
    Scans a directory for dependency files and extracts dependency information.
    Returns:
        inventory (list): List of dependency objects.
        metadata (dict): Summary metrics.
        dependency_tree (dict): Nested dependency tree (currently for package-lock.json).
    """
    inventory = []
    metadata = {
        'total_files_scanned': 0,
        'languages_detected': set(),
        'total_dependencies': 0,
        'warnings': [],
        'license_distribution': {}
    }
    
    # Root of the dependency tree
    dependency_tree = {'name': 'root', 'children': []}
    
    for root, dirs, files in os.walk(directory_path):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        
        for file in files:
            metadata['total_files_scanned'] += 1
            file_path = os.path.join(root, file)
            relative_path = os.path.relpath(file_path, directory_path)
            
            # Python
            if file == 'requirements.txt':
                metadata['languages_detected'].add('Python')
                parse_requirements_txt(file_path, relative_path, inventory, metadata)
            
            # Node.js (prioritize lock file for tree)
            elif file == 'package-lock.json':
                metadata['languages_detected'].add('JavaScript/Node.js')
                parse_package_lock_json(file_path, relative_path, inventory, metadata, dependency_tree)
            elif file == 'package.json':
                # Only parse if we haven't processed lock file (or to get top level correctness)
                # For simplicity in this demo, strict existence check isn't done across files, 
                # but we avoid double counting if we see lock file later? 
                # Ideally, we merge. For now let's just parse it as "Direct Dependencies"
                metadata['languages_detected'].add('JavaScript/Node.js')
                parse_package_json(file_path, relative_path, inventory, metadata)
                
            # Java (Maven)
            elif file == 'pom.xml':
                metadata['languages_detected'].add('Java')
                inventory.append({
                    'name': 'Maven Project',
                    'version': 'Detected via pom.xml',
                    'type': 'maven',
                    'file': relative_path,
                    'license': 'Unknown',
                    'risk': 'Medium' # Unknown license
                })
                
            # Go
            elif file == 'go.mod':
                metadata['languages_detected'].add('Go')
                parse_go_mod(file_path, relative_path, inventory, metadata)

    # De-duplicate inventory based on name+version
    unique_inventory = {f"{i['name']}@{i['version']}": i for i in inventory}.values()
    inventory = list(unique_inventory)

    metadata['total_dependencies'] = len(inventory)
    metadata['languages_detected'] = list(metadata['languages_detected'])
    
    # Build License Distribution
    for item in inventory:
        lic = item.get('license', 'Unknown')
        metadata['license_distribution'][lic] = metadata['license_distribution'].get(lic, 0) + 1
        
    return inventory, metadata, dependency_tree

def analyze_risk(license_name):
    """Simple risk heuristic based on license."""
    license_name = license_name.lower()
    if 'gpl' in license_name:
        return 'High' # Viral license
    if 'unknown' in license_name:
        return 'Medium'
    return 'Low'

def parse_requirements_txt(file_path, relative_path, inventory, metadata):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    match = re.match(r'^([a-zA-Z0-9_\-]+)(?:==|>=|<=|~=)(.+)$', line)
                    if match:
                        name, version = match.groups()
                        inventory.append({
                            'name': name,
                            'version': version,
                            'type': 'pypi',
                            'file': relative_path,
                            'license': 'Unknown', # Python metadata requires API text
                            'risk': 'Medium'
                        })
                    else:
                        inventory.append({
                            'name': line.split()[0], 
                            'version': 'latest',
                            'type': 'pypi',
                            'file': relative_path,
                            'license': 'Unknown',
                            'risk': 'Medium'
                        })
    except Exception as e:
        print(f"Error reading {file_path}: {e}")

def parse_package_json(file_path, relative_path, inventory, metadata):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            data = json.load(f)
            dependencies = data.get('dependencies', {})
            devDependencies = data.get('devDependencies', {})
            all_deps = {**dependencies, **devDependencies}
            
            for name, version in all_deps.items():
                clean_version = version.replace('^', '').replace('~', '')
                inventory.append({
                    'name': name,
                    'version': clean_version,
                    'type': 'npm',
                    'file': relative_path,
                    'license': 'Unknown',
                    'risk': 'Medium'
                })
            
            if not data.get('license'):
                metadata['warnings'].append(f"No license in {relative_path}")
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")

def parse_package_lock_json(file_path, relative_path, inventory, metadata, dependency_tree):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            data = json.load(f)
            
            # recursive function to build tree
            def process_deps(deps_dict, parent_node):
                if not deps_dict:
                    return
                for name, info in deps_dict.items():
                    version = info.get('version', 'unknown')
                    # package-lock v3 usually puts everything in 'packages', v1/v2 in 'dependencies'
                    # Handling v1/v2 structure here primarily as it's more nested in a way that matches tree
                    
                    node = {
                        'name': name,
                        'version': version,
                        'children': []
                    }
                    
                    # Add to flat inventory
                    # Check resolved for registry, or check dev
                    dev = info.get('dev', False)
                    # Attempt to resolve license if locked (usually not in v1 lockfile, but sometimes integrity/resolved links)
                    # We will default to Unknown unless we had a better source
                    
                    inventory.append({
                        'name': name,
                        'version': version,
                        'type': 'npm',
                        'file': relative_path,
                        'license': 'Unknown', # Lock files don't carry license
                        'is_dev': dev,
                        'risk': 'Medium'
                    })
                    
                    # Recurse
                    if 'dependencies' in info:
                        process_deps(info['dependencies'], node)
                    
                    parent_node['children'].append(node)
            
            # Start processing
            # Check packages first (modern npm) or dependencies (legacy)
            if 'dependencies' in data:
                 process_deps(data['dependencies'], dependency_tree)
            elif 'packages' in data:
                # 'packages' is flat map "" -> root, "node_modules/a" -> info
                # This is harder to tree-ify without parsing paths. 
                # Fallback: Just dump them as flat for inventory, tree node as direct children
                for key, info in data.get('packages', {}).items():
                    if key == "": continue
                    name = key.replace('node_modules/', '') # rough approx
                    inventory.append({
                        'name': name,
                        'version': info.get('version', 'unknown'),
                        'type': 'npm',
                        'file': relative_path,
                        'license': info.get('license', 'Unknown'), # v3 has license!
                        'risk': analyze_risk(info.get('license', 'Unknown'))
                    })
                    # Add to tree as flat child (limitation of parsing flat packages map quickly)
                    dependency_tree['children'].append({'name': name, 'version': info.get('version'), 'children': []})

    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        metadata['warnings'].append(f"Failed to parse lockfile {relative_path}")

def parse_go_mod(file_path, relative_path, inventory, metadata):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('module') or line.startswith('go '):
                    continue
                parts = line.split()
                if len(parts) >= 2:
                     inventory.append({
                        'name': parts[0],
                        'version': parts[1],
                        'type': 'go',
                        'file': relative_path,
                        'license': 'Unknown',
                        'risk': 'Medium'
                    })
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
