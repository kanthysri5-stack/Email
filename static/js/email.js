// Email list functionality
document.addEventListener('DOMContentLoaded', function() {
    // Handle email selection
    const emailItems = document.querySelectorAll('.email-item');
    emailItems.forEach(item => {
        item.addEventListener('click', function(e) {
            if (!e.target.classList.contains('no-email-link')) {
                window.location.href = this.dataset.emailUrl || `/email/${this.dataset.emailId}`;
            }
        });
    });

    // Handle bulk actions
    const bulkActions = document.querySelector('.bulk-actions');
    const checkboxes = document.querySelectorAll('.email-checkbox');
    
    checkboxes.forEach(checkbox => {
        checkbox.addEventListener('change', function() {
            const checkedCount = document.querySelectorAll('.email-checkbox:checked').length;
            if (checkedCount > 0) {
                bulkActions.classList.remove('d-none');
            } else {
                bulkActions.classList.add('d-none');
            }
        });
    });
});

// Handle file uploads in compose form
function setupFileUploads() {
    const fileInput = document.getElementById('attachments');
    const fileList = document.getElementById('attachment-list');
    
    if (fileInput && fileList) {
        fileInput.addEventListener('change', function(e) {
            fileList.innerHTML = '';
            
            if (this.files.length === 0) return;
            
            Array.from(this.files).forEach((file, index) => {
                const item = document.createElement('div');
                item.className = 'attachment-item';
                item.innerHTML = `
                    <span class="file-name">${file.name}</span>
                    <span class="file-size">${formatFileSize(file.size)}</span>
                    <span class="remove-attachment" data-index="${index}">
                        <i class="bi bi-x-circle"></i>
                    </span>
                `;
                fileList.appendChild(item);
                
                item.querySelector('.remove-attachment').addEventListener('click', function() {
                    removeFileFromInput(index);
                    fileList.removeChild(item);
                });
            });
        });
    }
}

function removeFileFromInput(index) {
    const input = document.getElementById('attachments');
    const files = Array.from(input.files);
    files.splice(index, 1);
    
    const dataTransfer = new DataTransfer();
    files.forEach(file => dataTransfer.items.add(file));
    input.files = dataTransfer.files;
}