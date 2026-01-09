import os
import sys
import shutil
import unittest
# Add parent dir to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.scanner import scan_directory
from utils.sbom_generator import generate_sbom_json, generate_sbom_pdf

class TestSBOMSystem(unittest.TestCase):
    def setUp(self):
        # Create a dummy project structure
        self.test_dir = 'tests/dummy_project'
        os.makedirs(self.test_dir, exist_ok=True)
        
        # Create requirements.txt
        with open(os.path.join(self.test_dir, 'requirements.txt'), 'w') as f:
            f.write("flask==2.0.1\nrequests>=2.25.1")
            
        # Create complex package-lock.json (simulated)
        # Tree: express -> cookie -> signature
        lock_data = {
            "name": "test-project",
            "version": "1.0.0",
            "dependencies": {
                "express": {
                    "version": "4.17.1",
                    "dependencies": {
                        "cookie": {
                            "version": "0.4.1",
                            "dependencies": {
                                "signature": { "version": "1.0.6" }
                            }
                        }
                    }
                }
            }
        }
        with open(os.path.join(self.test_dir, 'package-lock.json'), 'w') as f:
            json.dump(lock_data, f)
            
        self.output_dir = 'tests/output'
        os.makedirs(self.output_dir, exist_ok=True)

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
        if os.path.exists(self.output_dir):
            shutil.rmtree(self.output_dir)

    def test_end_to_end_logic(self):
        print("Scannning directory...")
        inventory, metadata, tree = scan_directory(self.test_dir)
        
        # Verify Scanner
        self.assertIn('Python', metadata['languages_detected'])
        self.assertIn('JavaScript/Node.js', metadata['languages_detected'])
        
        # Check dependencies
        deps = {item['name']: item for item in inventory}
        self.assertIn('flask', deps)
        self.assertIn('cookie', deps)     # from lock file nested
        self.assertIn('signature', deps)  # deep nested
        
        # Verify Tree
        self.assertEqual(tree['children'][0]['name'], 'express')
        self.assertEqual(tree['children'][0]['children'][0]['name'], 'cookie')
        
        # Verify Risk
        self.assertIn('Unknown', deps['flask']['license'])
        self.assertEqual(deps['flask']['risk'], 'Medium')

        print("Generating SBOMs...")
        json_path = generate_sbom_json(inventory, metadata, 'test_scan', self.output_dir)
        pdf_path = generate_sbom_pdf(inventory, metadata, 'test_scan', self.output_dir)
        
        # Verify artifacts
        self.assertTrue(os.path.exists(json_path))
        self.assertTrue(os.path.exists(pdf_path))
        
        print(f"Artifacts created: {json_path}, {pdf_path}")

if __name__ == '__main__':
    unittest.main()
