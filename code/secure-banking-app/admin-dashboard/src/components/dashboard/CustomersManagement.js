import React, { useState, useEffect } from 'react';
import { useSocket } from '../../context/SocketContext';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Button,
  Alert,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Chip,
  IconButton,
  Tooltip,
} from '@mui/material';
import {
  DataGrid,
  GridToolbar,
} from '@mui/x-data-grid';
import {
  CheckCircle as ApproveIcon,
  Cancel as RejectIcon,
  Refresh as RefreshIcon,
} from '@mui/icons-material';
import axios from 'axios';

const CustomersManagement = () => {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [actionType, setActionType] = useState(''); // 'approve' or 'reject'
  const [reason, setReason] = useState('');
  const [processing, setProcessing] = useState(false);
  const { transactionNotifications } = useSocket();

  useEffect(() => {
    fetchCustomers();
  }, []);

  // Refresh customer data when transactions occur
  useEffect(() => {
    if (transactionNotifications.length > 0) {
      fetchCustomers();
    }
  }, [transactionNotifications]);

  const fetchCustomers = async () => {
    try {
      setLoading(true);
      const response = await axios.get('/api/admin/users');
      const usersData = response.data;
      setCustomers(usersData.users || usersData || []);
      setError('');
    } catch (err) {
      console.error('Error fetching customers:', err);
      setError('Failed to load customers');
    } finally {
      setLoading(false);
    }
  };

  const handleAction = (customer, action) => {
    setSelectedCustomer(customer);
    setActionType(action);
    setDialogOpen(true);
    setReason('');
  };

  const handleConfirmAction = async () => {
    if (!selectedCustomer) return;

    try {
      setProcessing(true);
      const endpoint = `/api/admin/users/${selectedCustomer.id}/kyc/${actionType}`;
      const payload = actionType === 'reject' ? { reason } : {};
      
      await axios.post(endpoint, payload);
      
      setDialogOpen(false);
      setSelectedCustomer(null);
      setActionType('');
      setReason('');
      await fetchCustomers();
      
    } catch (err) {
      console.error(`Error ${actionType}ing KYC:`, err);
      setError(`Failed to ${actionType} KYC verification`);
    } finally {
      setProcessing(false);
    }
  };

  const getKycStatusColor = (status) => {
    switch (status) {
      case 'approved': return 'success';
      case 'rejected': return 'error';
      case 'pending': return 'warning';
      default: return 'default';
    }
  };

  const columns = [
    { field: 'id', headerName: 'ID', width: 80 },
    {
      field: 'fullName',
      headerName: 'Full Name',
      width: 200,
      valueGetter: (params) => {
        if (!params || !params.row) return '';
        return `${params.row.first_name || ''} ${params.row.last_name || ''}`;
      },
    },
    { field: 'email', headerName: 'Email', width: 250 },
    { field: 'phone', headerName: 'Phone', width: 150 },
    {
      field: 'kyc_status',
      headerName: 'KYC Status',
      width: 130,
      renderCell: (params) => (
        <Chip
          label={params.value}
          color={getKycStatusColor(params.value)}
          size="small"
        />
      ),
    },
    {
      field: 'is_verified',
      headerName: 'Verified',
      width: 100,
      renderCell: (params) => (
        <Chip
          label={params.value ? 'Yes' : 'No'}
          color={params.value ? 'success' : 'default'}
          size="small"
        />
      ),
    },
    {
      field: 'created_at',
      headerName: 'Registered',
      width: 150,
      valueFormatter: (params) => {
        if (!params || !params.value) return '';
        try {
          return new Date(params.value).toLocaleDateString();
        } catch (error) {
          return '';
        }
      },
    },
    {
      field: 'actions',
      headerName: 'Actions',
      width: 150,
      sortable: false,
      renderCell: (params) => {
        const customer = params.row;
        if (customer.kyc_status === 'pending') {
          return (
            <Box>
              <Tooltip title="Approve KYC">
                <IconButton
                  size="small"
                  color="success"
                  onClick={() => handleAction(customer, 'approve')}
                >
                  <ApproveIcon />
                </IconButton>
              </Tooltip>
              <Tooltip title="Reject KYC">
                <IconButton
                  size="small"
                  color="error"
                  onClick={() => handleAction(customer, 'reject')}
                >
                  <RejectIcon />
                </IconButton>
              </Tooltip>
            </Box>
          );
        }
        return (
          <Typography variant="body2" color="text.secondary">
            {customer.kyc_status === 'approved' ? 'Approved' : 'Rejected'}
          </Typography>
        );
      },
    },
  ];

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          Customers Management
        </Typography>
        <Button
          variant="outlined"
          startIcon={<RefreshIcon />}
          onClick={fetchCustomers}
          disabled={loading}
        >
          Refresh
        </Button>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      <Card>
        <CardContent>
          <Box sx={{ height: 600, width: '100%' }}>
            <DataGrid
              rows={customers}
              columns={columns}
              initialState={{
                pagination: {
                  paginationModel: {
                    pageSize: 10,
                  },
                },
              }}
              pageSizeOptions={[10, 25, 50]}
              loading={loading}
              disableRowSelectionOnClick
              slots={{ toolbar: GridToolbar }}
              slotProps={{
                toolbar: {
                  showQuickFilter: true,
                  quickFilterProps: { debounceMs: 500 },
                },
              }}
            />
          </Box>
        </CardContent>
      </Card>

      {/* Action Confirmation Dialog */}
      <Dialog open={dialogOpen} onClose={() => setDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>
          {actionType === 'approve' ? 'Approve KYC' : 'Reject KYC'}
        </DialogTitle>
        <DialogContent>
          <Typography variant="body1" gutterBottom>
            Are you sure you want to {actionType} KYC for{' '}
            {selectedCustomer?.first_name} {selectedCustomer?.last_name}?
          </Typography>
          
          {actionType === 'reject' && (
            <TextField
              fullWidth
              label="Reason for rejection"
              multiline
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              margin="normal"
              required
            />
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Cancel</Button>
          <Button
            onClick={handleConfirmAction}
            variant="contained"
            color={actionType === 'approve' ? 'success' : 'error'}
            disabled={processing || (actionType === 'reject' && !reason.trim())}
          >
            {processing ? 'Processing...' : `${actionType === 'approve' ? 'Approve' : 'Reject'}`}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default CustomersManagement;