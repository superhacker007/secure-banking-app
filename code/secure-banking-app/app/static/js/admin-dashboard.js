// Admin Dashboard JavaScript

const API_BASE = '/api';
let authToken = localStorage.getItem('token');
let currentUser = JSON.parse(localStorage.getItem('user') || '{}');

// Check authentication on page load
document.addEventListener('DOMContentLoaded', function() {
    if (!authToken || !currentUser.role || currentUser.role !== 'admin') {
        window.location.href = '/admin/login';
        return;
    }
    
    initializeDashboard();
});

function initializeDashboard() {
    updateAdminInfo();
    loadDashboardStats();
    setupEventListeners();
}

function updateAdminInfo() {
    const adminInfo = document.getElementById('adminInfo');
    if (adminInfo) {
        adminInfo.textContent = `Welcome, ${currentUser.first_name} ${currentUser.last_name}`;
    }
}

function setupEventListeners() {
    // Deposit form
    const depositForm = document.getElementById('depositForm');
    if (depositForm) {
        depositForm.addEventListener('submit', handleDeposit);
    }
    
    // Withdrawal form
    const withdrawalForm = document.getElementById('withdrawalForm');
    if (withdrawalForm) {
        withdrawalForm.addEventListener('submit', handleWithdrawal);
    }
}

// Navigation functions
function showSection(sectionName) {
    // Hide all sections
    document.querySelectorAll('.section').forEach(section => {
        section.style.display = 'none';
    });
    
    // Remove active class from all nav links
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
    });
    
    // Show selected section
    const section = document.getElementById(sectionName);
    if (section) {
        section.style.display = 'block';
    }
    
    // Add active class to clicked nav link
    event.target.classList.add('active');
    
    // Load data for the section
    switch(sectionName) {
        case 'dashboard':
            loadDashboardStats();
            break;
        case 'customers':
            loadCustomers();
            break;
        case 'accounts':
            loadAccounts();
            break;
        case 'kyc':
            loadPendingKyc();
            break;
    }
}

// API helper function
async function apiCall(endpoint, options = {}) {
    const config = {
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${authToken}`
        },
        ...options
    };
    
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, config);
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.message || 'Request failed');
        }
        
        return data;
    } catch (error) {
        console.error('API call failed:', error);
        showAlert(error.message, 'danger');
        throw error;
    }
}

// Dashboard statistics
async function loadDashboardStats() {
    try {
        const stats = await apiCall('/admin/dashboard');
        
        document.getElementById('totalUsers').textContent = stats.total_users || 0;
        document.getElementById('totalAccounts').textContent = stats.total_accounts || 0;
        document.getElementById('pendingKyc').textContent = stats.pending_kyc || 0;
        document.getElementById('totalBalance').textContent = `GHS ${parseFloat(stats.total_balance || 0).toFixed(2)}`;
        
    } catch (error) {
        console.error('Failed to load dashboard stats:', error);
    }
}

// Load customers
async function loadCustomers() {
    try {
        const users = await apiCall('/admin/users');
        const tbody = document.getElementById('customersTable');
        
        if (users.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center">No customers found</td></tr>';
            return;
        }
        
        tbody.innerHTML = users.map(user => `
            <tr>
                <td>${user.id}</td>
                <td>${user.first_name} ${user.last_name}</td>
                <td>${user.email}</td>
                <td>${user.phone || 'N/A'}</td>
                <td><span class="badge bg-${getKycStatusColor(user.kyc_status)}">${user.kyc_status}</span></td>
                <td><span class="badge bg-${user.is_verified ? 'success' : 'warning'}">${user.is_verified ? 'Yes' : 'No'}</span></td>
                <td>
                    ${!user.is_verified ? `
                        <button class="btn btn-sm btn-success me-1" onclick="approveKyc(${user.id})">
                            <i class="fas fa-check"></i> Approve
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="rejectKyc(${user.id})">
                            <i class="fas fa-times"></i> Reject
                        </button>
                    ` : '<span class="text-muted">Verified</span>'}
                </td>
            </tr>
        `).join('');
        
    } catch (error) {
        document.getElementById('customersTable').innerHTML = 
            '<tr><td colspan="7" class="text-center text-danger">Failed to load customers</td></tr>';
    }
}

// Load accounts
async function loadAccounts() {
    try {
        const accounts = await apiCall('/admin/accounts');
        const tbody = document.getElementById('accountsTable');
        
        if (accounts.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center">No accounts found</td></tr>';
            return;
        }
        
        tbody.innerHTML = accounts.map(account => `
            <tr>
                <td>${account.account_number}</td>
                <td>${account.account_name}</td>
                <td><span class="badge bg-info">${account.account_type}</span></td>
                <td class="balance-positive">GHS ${parseFloat(account.balance).toFixed(2)}</td>
                <td><span class="badge bg-${getStatusColor(account.status)}">${account.status}</span></td>
                <td>
                    ${account.status === 'active' ? `
                        <button class="btn btn-sm btn-warning me-1" onclick="freezeAccount(${account.id})">
                            <i class="fas fa-lock"></i> Freeze
                        </button>
                    ` : account.status === 'suspended' ? `
                        <button class="btn btn-sm btn-success me-1" onclick="unfreezeAccount(${account.id})">
                            <i class="fas fa-unlock"></i> Unfreeze
                        </button>
                    ` : ''}
                    <button class="btn btn-sm btn-primary" onclick="viewAccountDetails(${account.id})">
                        <i class="fas fa-eye"></i> View
                    </button>
                </td>
            </tr>
        `).join('');
        
    } catch (error) {
        document.getElementById('accountsTable').innerHTML = 
            '<tr><td colspan="6" class="text-center text-danger">Failed to load accounts</td></tr>';
    }
}

// Load pending KYC
async function loadPendingKyc() {
    try {
        const users = await apiCall('/admin/users?kyc_status=pending');
        const tbody = document.getElementById('kycTable');
        
        if (users.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center">No pending KYC verifications</td></tr>';
            return;
        }
        
        tbody.innerHTML = users.map(user => `
            <tr>
                <td>${user.id}</td>
                <td>${user.first_name} ${user.last_name}</td>
                <td>${user.email}</td>
                <td>${user.phone || 'N/A'}</td>
                <td><span class="badge bg-warning">Pending</span></td>
                <td>
                    <button class="btn btn-sm btn-success me-1" onclick="approveKyc(${user.id})">
                        <i class="fas fa-check"></i> Approve
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="rejectKyc(${user.id})">
                        <i class="fas fa-times"></i> Reject
                    </button>
                </td>
            </tr>
        `).join('');
        
    } catch (error) {
        document.getElementById('kycTable').innerHTML = 
            '<tr><td colspan="6" class="text-center text-danger">Failed to load KYC data</td></tr>';
    }
}

// KYC functions
async function approveKyc(userId) {
    if (!confirm('Are you sure you want to approve this KYC?')) return;
    
    try {
        await apiCall(`/admin/users/${userId}/kyc/approve`, { method: 'POST' });
        showAlert('KYC approved successfully!', 'success');
        loadCustomers();
        loadPendingKyc();
        loadDashboardStats();
    } catch (error) {
        console.error('Failed to approve KYC:', error);
    }
}

async function rejectKyc(userId) {
    const reason = prompt('Please provide a reason for rejection:');
    if (!reason) return;
    
    try {
        await apiCall(`/admin/users/${userId}/kyc/reject`, {
            method: 'POST',
            body: JSON.stringify({ reason })
        });
        showAlert('KYC rejected successfully!', 'success');
        loadCustomers();
        loadPendingKyc();
        loadDashboardStats();
    } catch (error) {
        console.error('Failed to reject KYC:', error);
    }
}

// Account management functions
async function freezeAccount(accountId) {
    const reason = prompt('Please provide a reason for freezing this account:');
    if (!reason) return;
    
    try {
        await apiCall(`/admin/accounts/${accountId}/freeze`, {
            method: 'POST',
            body: JSON.stringify({ reason })
        });
        showAlert('Account frozen successfully!', 'success');
        loadAccounts();
    } catch (error) {
        console.error('Failed to freeze account:', error);
    }
}

async function unfreezeAccount(accountId) {
    if (!confirm('Are you sure you want to unfreeze this account?')) return;
    
    try {
        await apiCall(`/admin/accounts/${accountId}/unfreeze`, { method: 'POST' });
        showAlert('Account unfrozen successfully!', 'success');
        loadAccounts();
    } catch (error) {
        console.error('Failed to unfreeze account:', error);
    }
}

// Transaction functions
async function handleDeposit(event) {
    event.preventDefault();
    
    const accountNumber = document.getElementById('depositAccountNumber').value;
    const amount = document.getElementById('depositAmount').value;
    const description = document.getElementById('depositDescription').value;
    
    if (!accountNumber || !amount || !description) {
        showAlert('Please fill in all fields', 'warning');
        return;
    }
    
    try {
        // Find account by account number
        const accounts = await apiCall('/admin/accounts');
        const account = accounts.find(acc => acc.account_number === accountNumber);
        
        if (!account) {
            showAlert('Account not found', 'danger');
            return;
        }
        
        await apiCall(`/admin/accounts/${account.id}/deposit`, {
            method: 'POST',
            body: JSON.stringify({
                amount: parseFloat(amount),
                description: description
            })
        });
        
        showAlert(`Deposit of GHS ${amount} processed successfully!`, 'success');
        document.getElementById('depositForm').reset();
        loadDashboardStats();
        
    } catch (error) {
        console.error('Failed to process deposit:', error);
    }
}

async function handleWithdrawal(event) {
    event.preventDefault();
    
    const accountNumber = document.getElementById('withdrawalAccountNumber').value;
    const amount = document.getElementById('withdrawalAmount').value;
    const description = document.getElementById('withdrawalDescription').value;
    
    if (!accountNumber || !amount || !description) {
        showAlert('Please fill in all fields', 'warning');
        return;
    }
    
    try {
        // Find account by account number
        const accounts = await apiCall('/admin/accounts');
        const account = accounts.find(acc => acc.account_number === accountNumber);
        
        if (!account) {
            showAlert('Account not found', 'danger');
            return;
        }
        
        await apiCall(`/admin/accounts/${account.id}/withdraw`, {
            method: 'POST',
            body: JSON.stringify({
                amount: parseFloat(amount),
                description: description
            })
        });
        
        showAlert(`Withdrawal of GHS ${amount} processed successfully!`, 'success');
        document.getElementById('withdrawalForm').reset();
        loadDashboardStats();
        
    } catch (error) {
        console.error('Failed to process withdrawal:', error);
    }
}

// Utility functions
function getKycStatusColor(status) {
    switch(status) {
        case 'pending': return 'warning';
        case 'approved': return 'success';
        case 'rejected': return 'danger';
        default: return 'secondary';
    }
}

function getStatusColor(status) {
    switch(status) {
        case 'active': return 'success';
        case 'suspended': return 'warning';
        case 'closed': return 'danger';
        case 'pending': return 'info';
        default: return 'secondary';
    }
}

function showAlert(message, type = 'info') {
    const alertContainer = document.getElementById('alertContainer');
    if (!alertContainer) return;
    
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    alertContainer.appendChild(alertDiv);
    
    // Auto-dismiss after 5 seconds
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, 5000);
}

function refreshData() {
    loadDashboardStats();
    loadCustomers();
    loadAccounts();
    loadPendingKyc();
    showAlert('Data refreshed successfully!', 'success');
}

function logout() {
    if (confirm('Are you sure you want to logout?')) {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        window.location.href = '/admin/login';
    }
}

// View account details (placeholder)
function viewAccountDetails(accountId) {
    showAlert('Account details view - Coming soon!', 'info');
}