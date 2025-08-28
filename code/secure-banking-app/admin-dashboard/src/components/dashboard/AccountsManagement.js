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
  Lock as FreezeIcon,
  LockOpen as UnfreezeIcon,
  Refresh as RefreshIcon,
} from '@mui/icons-material';
import axios from 'axios';

const AccountsManagement = () => {
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedAccount, setSelectedAccount] = useState(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [actionType, setActionType] = useState('');
  const [reason, setReason] = useState('');
  const [processing, setProcessing] = useState(false);
  const { balanceUpdates, clearBalanceUpdate } = useSocket();

  useEffect(() => {
    fetchAccounts();
  }, []);

  // Listen for real-time balance updates
  useEffect(() => {
    Object.entries(balanceUpdates).forEach(([accountId, balanceData]) => {
      setAccounts(prevAccounts => 
        prevAccounts.map(account => 
          account.id === parseInt(accountId) 
            ? {
                ...account, 
                balance: balanceData.balance,
                available_balance: balanceData.available_balance,
                updated_at: balanceData.updated_at
              }
            : account
        )
      );
      // Clear the update after applying it
      clearBalanceUpdate(accountId);
    });
  }, [balanceUpdates, clearBalanceUpdate]);

  const fetchAccounts = async () => {
    try {
      setLoading(true);
      const response = await axios.get('/api/admin/accounts');
      const accountsData = response.data;
      setAccounts(accountsData.accounts || accountsData || []);
      setError('');
    } catch (err) {
      console.error('Error fetching accounts:', err);
      setError('Failed to load accounts');
    } finally {
      setLoading(false);
    }
  };

  const handleAction = (account, action) => {
    setSelectedAccount(account);
    setActionType(action);
    setDialogOpen(true);
    setReason('');
  };

  const handleConfirmAction = async () => {
    if (!selectedAccount) return;

    try {
      setProcessing(true);
      const endpoint = `/api/admin/accounts/${selectedAccount.id}/${actionType}`;
      const payload = actionType === 'freeze' ? { reason } : {};
      
      await axios.post(endpoint, payload);
      
      setDialogOpen(false);
      setSelectedAccount(null);
      setActionType('');
      setReason('');
      await fetchAccounts();
      
    } catch (err) {
      console.error(`Error ${actionType}ing account:`, err);
      setError(`Failed to ${actionType} account`);
    } finally {
      setProcessing(false);
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'active': return 'success';
      case 'suspended': return 'warning';
      case 'closed': return 'error';
      default: return 'default';
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-GH', {
      style: 'currency',
      currency: 'GHS',
    }).format(amount || 0);
  };

  const columns = [
    { field: 'account_number', headerName: 'Account Number', width: 150 },
    { field: 'account_name', headerName: 'Account Name', width: 200 },
    {
      field: 'account_type',
      headerName: 'Type',
      width: 120,
      renderCell: (params) => (
        <Chip label={params.value} color="info" size="small" />
      ),
    },
    {
      field: 'balance',
      headerName: 'Balance',
      width: 150,
      valueFormatter: (params) => {
        if (!params || params.value === undefined) return formatCurrency(0);
        return formatCurrency(params.value);
      },
    },
    {
      field: 'status',
      headerName: 'Status',
      width: 120,
      renderCell: (params) => (
        <Chip
          label={params.value}
          color={getStatusColor(params.value)}
          size="small"
        />
      ),
    },
    {
      field: 'is_frozen',
      headerName: 'Frozen',
      width: 100,
      renderCell: (params) => (
        <Chip
          label={params.value ? 'Yes' : 'No'}
          color={params.value ? 'error' : 'success'}
          size="small"
        />
      ),
    },
    {
      field: 'created_at',
      headerName: 'Created',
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
        const account = params.row;
        return (
          <Box>
            {account.status === 'active' && !account.is_frozen ? (
              <Tooltip title="Freeze Account">
                <IconButton
                  size="small"
                  color="warning"
                  onClick={() => handleAction(account, 'freeze')}
                >
                  <FreezeIcon />
                </IconButton>
              </Tooltip>
            ) : account.status === 'suspended' || account.is_frozen ? (
              <Tooltip title="Unfreeze Account">
                <IconButton
                  size="small"
                  color="success"
                  onClick={() => handleAction(account, 'unfreeze')}
                >
                  <UnfreezeIcon />
                </IconButton>
              </Tooltip>
            ) : null}
          </Box>
        );
      },
    },
  ];

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          Accounts Management
        </Typography>
        <Button
          variant="outlined"
          startIcon={<RefreshIcon />}
          onClick={fetchAccounts}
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
              rows={accounts}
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
          {actionType === 'freeze' ? 'Freeze Account' : 'Unfreeze Account'}
        </DialogTitle>
        <DialogContent>
          <Typography variant="body1" gutterBottom>
            Are you sure you want to {actionType} account{' '}
            {selectedAccount?.account_number}?
          </Typography>
          
          {actionType === 'freeze' && (
            <TextField
              fullWidth
              label="Reason for freezing"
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
            color={actionType === 'freeze' ? 'warning' : 'success'}
            disabled={processing || (actionType === 'freeze' && !reason.trim())}
          >
            {processing ? 'Processing...' : `${actionType === 'freeze' ? 'Freeze' : 'Unfreeze'}`}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default AccountsManagement;