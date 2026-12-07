/**
 * Canon PIXMA G2010 Wireless Print Client
 */

// State
let selectedFile = null;
let documentMetadata = null;
let currentPreviewPage = 0;
let previewImages = [];

let printOptions = {
    orientation: 'portrait',
    color_mode: 'color',
    paper_size: 'a4',
    copies: 1
};

// DOM Elements
const fileInput = document.getElementById('file-input');
const dropzone = document.getElementById('dropzone');
const previewContainer = document.getElementById('preview-container');
const previewImage = document.getElementById('preview-image');
const prevPageBtn = document.getElementById('prev-page');
const nextPageBtn = document.getElementById('next-page');
const pageIndicator = document.getElementById('page-indicator');
const fileNameEl = document.getElementById('file-name');
const fileSpecsEl = document.getElementById('file-specs');
const btnRemoveFile = document.getElementById('btn-remove-file');

const printerSelect = document.getElementById('printer-select');
const btnRefreshPrinters = document.getElementById('btn-refresh-printers');
const btnSetDefault = document.getElementById('btn-set-default');
const canonStatusBadge = document.getElementById('canon-status-badge');
const canonOfflineAlert = document.getElementById('canon-offline-alert');

const copiesInput = document.getElementById('copies-input');
const btnCopiesMinus = document.getElementById('copies-minus');
const btnCopiesPlus = document.getElementById('copies-plus');

const btnPrint = document.getElementById('btn-print');
const btnTestPage = document.getElementById('btn-test-page');

// Modal Elements
const progressModal = document.getElementById('progress-modal');
const modalTitle = document.getElementById('modal-title');
const modalDesc = document.getElementById('modal-desc');
const modalSpinner = document.getElementById('modal-spinner');
const modalCloseBtn = document.getElementById('modal-close-btn');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initPrinterDiscovery();
    setupEventListeners();
    setupSegmentedControls();
});

// Setup event listeners
function setupEventListeners() {
    // Dropzone & File Input
    dropzone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileSelected);

    dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => {
        dropzone.classList.remove('dragover');
    });

    dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            fileInput.files = e.dataTransfer.files;
            handleFileSelected();
        }
    });

    btnRemoveFile.addEventListener('click', resetFileSelection);

    // Carousel Navigation
    prevPageBtn.addEventListener('click', () => {
        if (currentPreviewPage > 0) {
            currentPreviewPage--;
            updateCarouselView();
        }
    });

    nextPageBtn.addEventListener('click', () => {
        if (currentPreviewPage < previewImages.length - 1) {
            currentPreviewPage++;
            updateCarouselView();
        }
    });

    // Printer Actions
    btnRefreshPrinters.addEventListener('click', () => {
        btnRefreshPrinters.textContent = 'Refreshing...';
        initPrinterDiscovery().finally(() => {
            btnRefreshPrinters.textContent = '🔄 Refresh';
        });
    });

    btnSetDefault.addEventListener('click', handleSetDefaultPrinter);

    // Copies Stepper
    btnCopiesMinus.addEventListener('click', () => {
        let val = parseInt(copiesInput.value, 10) || 1;
        if (val > 1) {
            copiesInput.value = val - 1;
            printOptions.copies = val - 1;
        }
    });

    btnCopiesPlus.addEventListener('click', () => {
        let val = parseInt(copiesInput.value, 10) || 1;
        if (val < 99) {
            copiesInput.value = val + 1;
            printOptions.copies = val + 1;
        }
    });

    copiesInput.addEventListener('change', () => {
        let val = parseInt(copiesInput.value, 10) || 1;
        val = Math.max(1, Math.min(99, val));
        copiesInput.value = val;
        printOptions.copies = val;
    });

    // Main Print & Test Page
    btnPrint.addEventListener('click', handlePrintSubmission);
    btnTestPage.addEventListener('click', handlePrintTestPage);

    // Modal Close
    modalCloseBtn.addEventListener('click', () => {
        progressModal.style.display = 'none';
    });
}

// Setup Segmented Control Buttons (Orientation, Color, Paper Size)
function setupSegmentedControls() {
    document.querySelectorAll('.segmented-control').forEach(control => {
        const optionKey = control.dataset.option;
        const buttons = control.querySelectorAll('.segmented-btn');

        buttons.forEach(btn => {
            btn.addEventListener('click', () => {
                buttons.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                printOptions[optionKey] = btn.dataset.value;
            });
        });
    });
}

// Printer Discovery
async function initPrinterDiscovery() {
    try {
        const res = await fetch('/api/printers');
        const data = await res.json();

        printerSelect.innerHTML = '';

        if (data.printers.length === 0) {
            const opt = document.createElement('option');
            opt.value = '';
            opt.textContent = 'No printers detected on Windows';
            printerSelect.appendChild(opt);
            return;
        }

        let selectedPrinterName = null;

        data.printers.forEach(p => {
            const opt = document.createElement('option');
            opt.value = p.name;
            let label = p.name;
            if (p.is_canon) label += ' ★ [CANON G2010]';
            if (p.is_default) label += ' (System Default)';
            opt.textContent = label;

            printerSelect.appendChild(opt);

            // Auto-select Canon printer if found; otherwise default printer
            if (p.is_canon && !selectedPrinterName) {
                selectedPrinterName = p.name;
            } else if (p.is_default && !selectedPrinterName) {
                selectedPrinterName = p.name;
            }
        });

        if (selectedPrinterName) {
            printerSelect.value = selectedPrinterName;
        }

        // Update Canon status badge and alert banner
        if (data.canon_detected) {
            canonStatusBadge.innerHTML = '<span class="dot online"></span> Canon G2010 Ready';
            canonOfflineAlert.style.display = 'none';
        } else {
            canonStatusBadge.innerHTML = '<span class="dot offline"></span> Canon G2010 Not Detected';
            canonOfflineAlert.style.display = 'block';
        }

    } catch (err) {
        console.error('Failed to load printers:', err);
    }
}

// Set Windows Default Printer
async function handleSetDefaultPrinter() {
    const printerName = printerSelect.value;
    if (!printerName) return;

    try {
        btnSetDefault.textContent = 'Setting...';
        const res = await fetch('/api/printers/set-default', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ printer_name: printerName })
        });
        const result = await res.json();
        if (res.ok) {
            showModal('Default Printer Updated', `"${printerName}" is now the system default printer.`, false);
            await initPrinterDiscovery();
        } else {
            showModal('Error', result.detail || 'Could not set default printer.', false);
        }
    } catch (err) {
        showModal('Network Error', err.message, false);
    } finally {
        btnSetDefault.textContent = 'Set as Default';
    }
}

// File Selection & Upload for Preview
async function handleFileSelected() {
    const file = fileInput.files[0];
    if (!file) return;

    selectedFile = file;

    // Show loading preview
    dropzone.style.display = 'none';
    previewContainer.style.display = 'block';
    fileNameEl.textContent = file.name;
    fileSpecsEl.textContent = 'Inspecting document...';
    previewImage.src = '';
    btnPrint.disabled = true;

    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch('/api/documents/preview', {
            method: 'POST',
            body: formData
        });

        const data = await res.json();
        if (!res.ok) {
            throw new Error(data.detail || 'Failed to inspect file');
        }

        documentMetadata = data;
        previewImages = data.previews || [];
        currentPreviewPage = 0;

        fileSpecsEl.textContent = `${data.file_type} • ${data.file_size} • ${data.page_count} page${data.page_count > 1 ? 's' : ''}`;

        // Auto-set recommended orientation
        if (data.recommended_orientation) {
            setOrientation(data.recommended_orientation);
        }

        updateCarouselView();
        btnPrint.disabled = false;

    } catch (err) {
        alert('File Error: ' + err.message);
        resetFileSelection();
    }
}

function updateCarouselView() {
    if (previewImages.length === 0) {
        previewImage.style.display = 'none';
        return;
    }

    previewImage.style.display = 'block';
    previewImage.src = previewImages[currentPreviewPage];

    const total = documentMetadata.page_count;
    pageIndicator.textContent = `Page ${currentPreviewPage + 1} of ${total}`;

    prevPageBtn.style.visibility = (currentPreviewPage > 0) ? 'visible' : 'hidden';
    nextPageBtn.style.visibility = (currentPreviewPage < previewImages.length - 1) ? 'visible' : 'hidden';
}

function setOrientation(orientation) {
    printOptions.orientation = orientation;
    const orientationControl = document.querySelector('.segmented-control[data-option="orientation"]');
    if (orientationControl) {
        orientationControl.querySelectorAll('.segmented-btn').forEach(btn => {
            if (btn.dataset.value === orientation) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });
    }
}

function resetFileSelection() {
    selectedFile = null;
    documentMetadata = null;
    previewImages = [];
    fileInput.value = '';
    dropzone.style.display = 'block';
    previewContainer.style.display = 'none';
    btnPrint.disabled = true;
}

// Print Document Submission
async function handlePrintSubmission() {
    if (!selectedFile) {
        alert('Please select a document or photo first.');
        return;
    }

    const printerName = printerSelect.value;
    if (!printerName) {
        alert('Please select a printer.');
        return;
    }

    showModal(
        'Sending to Printer...',
        `Submitting "${selectedFile.name}" to Windows Print Spooler on "${printerName}". Please wait...`,
        true
    );

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('printer_name', printerName);
    formData.append('orientation', printOptions.orientation);
    formData.append('paper_size', printOptions.paper_size);
    formData.append('color_mode', printOptions.color_mode);
    formData.append('copies', printOptions.copies);

    try {
        const res = await fetch('/api/print', {
            method: 'POST',
            body: formData
        });

        const data = await res.json();

        if (res.ok && data.success) {
            showModal(
                '🖨️ Document Sent to Printer!',
                `${data.message}\n\nJob ID: ${data.job_id || 'Spooler active'}\nPages: ${data.total_pages}\nCopies: ${data.copies}\n\nPlease check the Canon PIXMA G2010 paper tray!`,
                false
            );
        } else {
            showModal(
                'Printing Failed',
                data.detail || data.message || 'An error occurred while printing.',
                false
            );
        }
    } catch (err) {
        showModal('Communication Error', 'Failed to reach print server: ' + err.message, false);
    }
}

// Print Test Calibration Sheet
async function handlePrintTestPage() {
    const printerName = printerSelect.value;
    if (!printerName) {
        alert('Please select a printer.');
        return;
    }

    showModal(
        'Printing Test Page...',
        `Generating and spooling Canon G2010 calibration test sheet to "${printerName}".`,
        true
    );

    try {
        const res = await fetch('/api/printers/test-page', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                printer_name: printerName,
                paper_size: printOptions.paper_size,
                orientation: 'portrait'
            })
        });

        const data = await res.json();

        if (res.ok && data.success) {
            showModal(
                '✅ Test Page Spooled!',
                `The test calibration sheet has been sent to "${printerName}".\n\n${data.message}`,
                false
            );
        } else {
            showModal(
                'Test Print Failed',
                data.detail || 'Could not submit test page to Windows Print Spooler.',
                false
            );
        }
    } catch (err) {
        showModal('Error', 'Failed to contact print server: ' + err.message, false);
    }
}

// Modal Helper
function showModal(title, description, isProcessing = false) {
    modalTitle.textContent = title;
    modalDesc.innerText = description;
    modalSpinner.style.display = isProcessing ? 'block' : 'none';
    modalCloseBtn.style.display = isProcessing ? 'none' : 'inline-block';
    progressModal.style.display = 'flex';
}
