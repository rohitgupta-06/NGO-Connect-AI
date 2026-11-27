/*
 * NGO Connect AI - Main JavaScript
 * Common utilities and functionality
 */

document.addEventListener('DOMContentLoaded', function () {

    // =========================================
    // Auto-dismiss alerts after 5 seconds
    // =========================================
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function (alert) {
        setTimeout(function () {
            const closeBtn = alert.querySelector('.btn-close');
            if (closeBtn) {
                closeBtn.click();
            }
        }, 5000);
    });


    // =========================================
    // OTP Input - Auto-advance to next field
    // =========================================
    const otpInputs = document.querySelectorAll('.otp-input');
    otpInputs.forEach(function (input, index) {
        input.addEventListener('input', function () {
            if (this.value.length === 1 && index < otpInputs.length - 1) {
                otpInputs[index + 1].focus();
            }
        });
        input.addEventListener('keydown', function (e) {
            if (e.key === 'Backspace' && this.value === '' && index > 0) {
                otpInputs[index - 1].focus();
            }
        });
    });


    // =========================================
    // Form validation feedback
    // =========================================
    const forms = document.querySelectorAll('.needs-validation');
    forms.forEach(function (form) {
        form.addEventListener('submit', function (event) {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add('was-validated');
        });
    });


    // =========================================
    // Confirm dangerous actions
    // =========================================
    const confirmButtons = document.querySelectorAll('[data-confirm]');
    confirmButtons.forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            const message = this.getAttribute('data-confirm') || 'Are you sure?';
            if (!confirm(message)) {
                e.preventDefault();
            }
        });
    });


    // =========================================
    // Image preview on file upload
    // =========================================
    const imageInputs = document.querySelectorAll('input[type="file"][data-preview]');
    imageInputs.forEach(function (input) {
        input.addEventListener('change', function () {
            const previewId = this.getAttribute('data-preview');
            const preview = document.getElementById(previewId);
            if (preview && this.files && this.files[0]) {
                const reader = new FileReader();
                reader.onload = function (e) {
                    preview.src = e.target.result;
                    preview.style.display = 'block';
                };
                reader.readAsDataURL(this.files[0]);
            }
        });
    });


    // =========================================
    // Format timestamps
    // =========================================
    const timestamps = document.querySelectorAll('[data-timestamp]');
    timestamps.forEach(function (el) {
        const ts = el.getAttribute('data-timestamp');
        if (ts) {
            const date = new Date(ts);
            el.textContent = date.toLocaleString('en-IN', {
                day: '2-digit',
                month: 'short',
                year: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            });
        }
    });


    // =========================================
    // Status badge helper
    // =========================================
    window.getStatusBadgeClass = function (status) {
        const classes = {
            'pending': 'badge-pending',
            'accepted': 'badge-accepted',
            'employee_assigned': 'badge-assigned',
            'pickup_in_progress': 'badge-pickup-progress',
            'picked_up': 'badge-picked-up',
            'out_for_delivery': 'badge-out-delivery',
            'delivered': 'badge-delivered',
            'completed': 'badge-completed',
            'rejected': 'badge-rejected',
            'cancelled': 'badge-cancelled'
        };
        return classes[status] || 'bg-secondary';
    };

});
