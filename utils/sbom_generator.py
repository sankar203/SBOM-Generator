import json
import os
import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

def generate_sbom_json(inventory, metadata, scan_id, output_folder):
    """
    Generates a JSON SBOM file.
    """
    output = {
        'bomFormat': 'CycloneDX', # Mimicking the standard
        'specVersion': '1.4',
        'serialNumber': f'urn:uuid:{scan_id}',
        'metadata': {
            'timestamp': datetime.datetime.now().isoformat(),
            'tools': [{'vendor': 'YourCompany', 'name': 'SBOMGenerator', 'version': '1.0'}],
            'component': {'type': 'application', 'name': 'Scanned Project'}
        },
        'components': [],
        'dependencies': [], # Could be populated with graph info
        'scanMetadata': metadata
    }
    
    for item in inventory:
        component = {
            'type': 'library',
            'name': item['name'],
            'version': item['version'],
            'purl': f"pkg:{item['type']}/{item['name']}@{item['version']}",
            'licenses': [{'license': {'id': item['license']}}]
        }
        output['components'].append(component)
        
    filename = f"sbom_{scan_id}.json"
    path = os.path.join(output_folder, filename)
    
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=4)
        
    return path

def generate_sbom_pdf(inventory, metadata, scan_id, output_folder):
    """
    Generates a PDF report using ReportLab.
    """
    filename = f"sbom_{scan_id}.pdf"
    path = os.path.join(output_folder, filename)
    
    doc = SimpleDocTemplate(path, pagesize=letter)
    local_styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = ParagraphStyle('Title', parent=local_styles['Title'], fontSize=24, spaceAfter=20)
    story.append(Paragraph("SBOM Report", title_style))
    story.append(Spacer(1, 12))
    
    # Metadata Section
    story.append(Paragraph("Scan Metadata", local_styles['Heading2']))
    meta_text = [
        f"Scan ID: {scan_id}",
        f"Date: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Total Files Scanned: {metadata['total_files_scanned']}",
        f"Total Dependencies: {metadata['total_dependencies']}",
        f"Languages: {', '.join(metadata['languages_detected'])}"
    ]
    for m in meta_text:
        story.append(Paragraph(m, local_styles['Normal']))
    story.append(Spacer(1, 20))
    
    # License Compliance
    story.append(Paragraph("License Compliance", local_styles['Heading2']))
    if metadata['license_distribution']:
        data = [['License', 'Count']]
        for lic, count in metadata['license_distribution'].items():
            data.append([lic, str(count)])
        t = Table(data, colWidths=[200, 100])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
            ('GRID', (0,0), (-1,-1), 1, colors.black)
        ]))
        story.append(t)
    else:
        story.append(Paragraph("No license data available.", local_styles['Normal']))
    story.append(Spacer(1, 20))

    # Risk Assessment / Warnings
    story.append(Paragraph("Risk Assessment", local_styles['Heading2']))
    red_style = ParagraphStyle('RedWarning', parent=local_styles['Normal'], textColor=colors.red)
    
    # High risk based on our simple heuristic in scanner
    high_risk_items = [i for i in inventory if i.get('risk') == 'High']
    if high_risk_items:
        story.append(Paragraph(f"CRITICAL: Found {len(high_risk_items)} High Risk components (GPL/Copyleft):", red_style))
        for item in high_risk_items:
             story.append(Paragraph(f"- {item['name']}@{item['version']} ({item['license']})", local_styles['Normal']))
    else:
        story.append(Paragraph("No critical license risks detected.", local_styles['Normal']))
        
    story.append(Spacer(1, 10))

    if metadata['warnings']:
        story.append(Paragraph(f"Scanner Warnings ({len(metadata['warnings'])})", local_styles['Heading3']))
        for w in metadata['warnings']:
            story.append(Paragraph(f"- {w}", red_style))
    story.append(Spacer(1, 20))

    # Inventory Table
    story.append(Paragraph("Dependency Inventory", local_styles['Heading2']))
    story.append(Spacer(1, 10))
    
    data = [['Name', 'Version', 'Type', 'License', 'Risk']]
    for item in inventory:
        data.append([
            item['name'][:30],
            item['version'][:15],
            item['type'],
            item['license'][:20],
            item.get('risk', 'Unknown')
        ])
    
    # Check if we have data, otherwise just headers
    if len(data) > 1:
        t = Table(data, colWidths=[150, 80, 60, 80, 150])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(t)
    else:
        story.append(Paragraph("No dependencies found.", local_styles['Normal']))
        
    doc.build(story)
    return path
