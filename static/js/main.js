document.addEventListener('DOMContentLoaded', () => {

    // Upload Logic
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');

    if (dropZone) {
        dropZone.addEventListener('click', () => fileInput.click());

        dropZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropZone.classList.add('dragover');
        });

        dropZone.addEventListener('dragleave', () => {
            dropZone.classList.remove('dragover');
        });

        dropZone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropZone.classList.remove('dragover');
            if (e.dataTransfer.files.length) {
                fileInput.files = e.dataTransfer.files;
                handleFiles(fileInput.files[0]);
            }
        });

        fileInput.addEventListener('change', () => {
            if (fileInput.files.length) {
                handleFiles(fileInput.files[0]);
            }
        });
    }

    // GitHub Scan Logic
    const scanGithubBtn = document.getElementById('scan-github-btn');
    if (scanGithubBtn) {
        scanGithubBtn.addEventListener('click', () => {
            const url = document.getElementById('github-url').value;
            if (!url) {
                alert('Please enter a valid URL');
                return;
            }
            startScan('github', null, url);
        });
    }

});

function handleFiles(file) {
    if (!file.name.endsWith('.zip')) {
        alert('Please upload a ZIP file containing your folder.');
        return;
    }
    startScan('upload', file);
}

function startScan(type, file = null, url = null) {
    const formData = new FormData();
    formData.append('type', type);
    if (file) formData.append('file', file);
    if (url) formData.append('url', url);

    document.getElementById('loader').classList.remove('d-none');

    fetch('/scan', {
        method: 'POST',
        body: formData
    })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                alert(data.error);
                document.getElementById('loader').classList.add('d-none');
            } else {
                // Redirect to results page, which will poll for status
                window.location.href = `/results/${data.scan_id}`;
            }
        })
        .catch(err => {
            console.error(err);
            alert('An error occurred');
            document.getElementById('loader').classList.add('d-none');
        });
}

// Polling Logic for Results Page
function checkStatus(scanId) {
    const interval = setInterval(() => {
        fetch(`/status/${scanId}`)
            .then(res => res.json())
            .then(data => {
                if (data.status === 'complete') {
                    clearInterval(interval);
                    renderResults(data.data);
                } else if (data.status === 'failed') {
                    clearInterval(interval);
                    alert('Scan failed: ' + data.error);
                }
            });
    }, 1000);
}

function renderResults(data) {
    const inventory = data.inventory;
    const metadata = data.metadata;
    const tree = data.tree;

    // Metrics
    document.getElementById('metric-files').innerText = metadata.total_files_scanned;
    document.getElementById('metric-deps').innerText = metadata.total_dependencies;
    document.getElementById('metric-internal').innerText = metadata.folders_count || 'N/A';

    // Languages
    const langContainer = document.getElementById('languages-list');
    langContainer.innerHTML = '';
    metadata.languages_detected.forEach(lang => {
        const badge = document.createElement('span');
        badge.className = 'badge bg-primary';
        badge.innerText = lang;
        langContainer.appendChild(badge);
    });

    // Warnings
    const warnContainer = document.getElementById('warnings-list');
    warnContainer.innerHTML = '';
    if (metadata.warnings.length === 0) {
        warnContainer.innerHTML = '<li>No warnings detected.</li>';
    } else {
        metadata.warnings.forEach(w => {
            const li = document.createElement('li');
            li.innerText = w;
            warnContainer.appendChild(li);
        });
    }

    // Inventory Table
    const tbody = document.getElementById('inventory-body');
    tbody.innerHTML = '';
    inventory.forEach(item => {
        const tr = document.createElement('tr');

        // Risk badge
        let riskBadge = '<span class="badge bg-success">Low</span>';
        if (item.risk === 'High') riskBadge = '<span class="badge bg-danger">High</span>';
        else if (item.risk === 'Medium') riskBadge = '<span class="badge bg-warning text-dark">Medium</span>';

        tr.innerHTML = ` 
            <td>${item.name}</td>
            <td><span class="badge bg-secondary">${item.version}</span></td>
            <td>${item.type}</td>
            <td>${item.license}</td>
            <td>${riskBadge}</td>
            <td class="text-muted small">${item.file}</td>
        `;
        tbody.appendChild(tr);
    });

    // Tree View
    const treeContainer = document.getElementById('tree-view');
    if (tree && tree.children && tree.children.length > 0) {
        treeContainer.innerHTML = buildTreeHtml(tree);
    } else {
        treeContainer.innerHTML = '<p>No nested dependency tree available (requires package-lock.json).</p>';
    }

    // License Chart
    const ctx = document.getElementById('licenseChart').getContext('2d');
    const licenseData = metadata.license_distribution || {};
    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: Object.keys(licenseData),
            datasets: [{
                data: Object.values(licenseData),
                backgroundColor: [
                    '#667eea', '#764ba2', '#ff6b6b', '#1dd1a1', '#feca57', '#5f27cd'
                ],
                borderWidth: 0
            }]
        },
        options: {
            plugins: {
                legend: { labels: { color: 'white' } }
            }
        }
    });

    // Risk Container
    const riskContainer = document.getElementById('risk-container');
    const highRisks = inventory.filter(i => i.risk === 'High');
    const mediumRisks = inventory.filter(i => i.risk === 'Medium');

    riskContainer.innerHTML = `
        <div class="alert alert-${highRisks.length > 0 ? 'danger' : 'success'} d-flex align-items-center">
            <i class="fas fa-exclamation-triangle me-3 fa-2x"></i>
            <div>
                <strong>${highRisks.length} High Risk Issues</strong><br>
                <span>${mediumRisks.length} Medium Risk (Unknown Licenses)</span>
            </div>
        </div>
    `;

    // Links
    document.getElementById('btn-json').href = data.json_url;
    document.getElementById('btn-pdf').href = data.pdf_url;
}

function buildTreeHtml(node) {
    let html = '<ul style="list-style-type: none; padding-left: 20px;">';
    if (node.children) {
        node.children.forEach(child => {
            html += `<li>
                <i class="fas fa-angle-right me-2 text-muted"></i>
                <span class="text-info">${child.name}</span> <span class="text-muted">@${child.version}</span>
                ${buildTreeHtml(child)}
            </li>`;
        });
    }
    html += '</ul>';
    return html;
}
