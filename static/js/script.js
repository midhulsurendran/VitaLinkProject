document.addEventListener('DOMContentLoaded', () => {
    console.log("Vital-Link QR System Active");

    // 1. Handle QR Download Button click
    const downloadBtn = document.querySelector('.btn-download');
    if (downloadBtn) {
        downloadBtn.addEventListener('click', () => {
            // Flash a small success message
            const statusMsg = document.createElement('p');
            statusMsg.innerText = "Downloading your life-saving ID...";
            statusMsg.style.color = "#27ae60";
            statusMsg.style.fontSize = "0.8rem";
            downloadBtn.parentElement.appendChild(statusMsg);
            
            setTimeout(() => {
                statusMsg.remove();
            }, 3000);
        });
    }

    // 2. Simple validation for Emergency Phone field
    const phoneInput = document.querySelector('input[type="tel"]');
    if (phoneInput) {
        phoneInput.addEventListener('input', (e) => {
            const value = e.target.value;
            // Remove non-numeric characters
            e.target.value = value.replace(/[^0-9+]/g, '');
        });
    }
});

// Function to print the emergency card (if user wants to print the screen)
function printEmergencyCard() {
    window.print();
}