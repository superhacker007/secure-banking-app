import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSocket } from '../context/SocketContext';
import {
  Box,
  Typography,
  Card,
  CardContent,
  TextField,
  Button,
  Alert,
  InputAdornment,
  Autocomplete,
  Chip,
  Avatar,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Divider,
} from '@mui/material';
import {
  Remove as RemoveIcon,
  Person as PersonIcon,
  Search as SearchIcon,
  Warning as WarningIcon,
} from '@mui/icons-material';
import axios from 'axios';
import { formatAmountInWords } from '../utils/numberToWords';

const WithdrawalPage = () => {
  const navigate = useNavigate();
  const [withdrawalForm, setWithdrawalForm] = useState({
    accountId: '',
    amount: '',
    description: 'Cash withdrawal',
  });
  const [processing, setProcessing] = useState(false);
  const [alert, setAlert] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [filteredAccounts, setFilteredAccounts] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedAccount, setSelectedAccount] = useState(null);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const { balanceUpdates, clearBalanceUpdate, transactionNotifications } = useSocket();

  // Fetch accounts on component mount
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
      clearBalanceUpdate(accountId);
    });
  }, [balanceUpdates, clearBalanceUpdate]);

  // Listen for transaction notifications to refresh account list
  useEffect(() => {
    if (transactionNotifications.length > 0) {
      fetchAccounts();
    }
  }, [transactionNotifications]);

  const fetchAccounts = async () => {
    try {
      const accountsResponse = await axios.get('/api/admin/accounts');
      const accountsData = accountsResponse.data;
      const accountsList = accountsData.accounts || accountsData || [];
      setAccounts(accountsList);
      setFilteredAccounts(accountsList);
    } catch (err) {
      console.error('Error fetching accounts:', err);
    }
  };

  const handleSearch = (searchValue) => {
    setSearchTerm(searchValue);
    
    if (!searchValue) {
      setFilteredAccounts(accounts);
      return;
    }

    const filtered = accounts.filter(account => {
      const searchLower = searchValue.toLowerCase();
      
      return (
        account.account_number?.toString().toLowerCase().includes(searchLower) ||
        account.account_name?.toLowerCase().includes(searchLower) ||
        account.user?.phone?.toString().includes(searchValue)
      );
    });
    
    setFilteredAccounts(filtered);
  };

  const showAlert = (message, severity = 'success') => {
    setAlert({ message, severity });
    setTimeout(() => {
      setAlert(null);
    }, 5000);
  };

  const handleWithdrawalSubmit = (e) => {
    e.preventDefault();
    if (!selectedAccount) {
      showAlert('Please select an account', 'error');
      return;
    }

    if (!withdrawalForm.amount || parseFloat(withdrawalForm.amount) <= 0) {
      showAlert('Please enter a valid amount', 'error');
      return;
    }

    const amount = parseFloat(withdrawalForm.amount);
    const availableBalance = parseFloat(selectedAccount.balance || 0);

    if (amount > availableBalance) {
      showAlert('Withdrawal amount exceeds available balance', 'error');
      return;
    }

    setShowConfirmation(true);
  };

  const handleConfirmWithdrawal = async () => {
    setProcessing(true);
    setShowConfirmation(false);

    try {
      await axios.post(`/api/admin/accounts/${selectedAccount.id}/withdraw`, {
        amount: parseFloat(withdrawalForm.amount),
        reference: withdrawalForm.description,
        notes: withdrawalForm.description,
      });

      showAlert(`Withdrawal of GHS ${withdrawalForm.amount} processed successfully for ${selectedAccount.user?.full_name}!`, 'success');
      setWithdrawalForm({ accountId: '', amount: '', description: 'Cash withdrawal' });
      setSelectedAccount(null);
      setSearchTerm('');
    } catch (err) {
      // Check if error is due to KYC verification requirement
      if (err.response?.data?.error_type === 'kyc_required') {
        const confirmRedirect = window.confirm(
          `${err.response.data.message}\n\n${err.response.data.details}\n\nWould you like to go to the KYC Management page to verify this user?`
        );
        
        if (confirmRedirect) {
          navigate('/kyc-management');
          return;
        }
      }
      
      const message = err.response?.data?.message || err.message || 'Withdrawal failed';
      showAlert(message, 'error');
    } finally {
      setProcessing(false);
    }
  };

  const handleCancelWithdrawal = () => {
    setShowConfirmation(false);
  };

  const formatAccountOption = (account) => {
    if (!account) return '';
    const ownerName = account.user?.full_name || account.account_name;
    
    return {
      ...account,
      displayName: `${account.account_number} - ${ownerName}`,
      balance: parseFloat(account.balance || 0).toFixed(2)
    };
  };

  const isInsufficientBalance = () => {
    if (!selectedAccount || !withdrawalForm.amount) return false;
    return parseFloat(withdrawalForm.amount) > parseFloat(selectedAccount.balance || 0);
  };

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 4 }}>
        <Avatar sx={{ bgcolor: 'error.main', mr: 2 }}>
          <RemoveIcon />
        </Avatar>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          Process Withdrawal
        </Typography>
      </Box>

      <Card sx={{ maxWidth: 600, mx: 'auto' }}>
        <CardContent sx={{ p: 4 }}>
          {alert && (
            <Alert severity={alert.severity} sx={{ mb: 3 }}>
              {alert.message}
            </Alert>
          )}

          <form onSubmit={handleWithdrawalSubmit}>
            <Box sx={{ mb: 3 }}>
              <Autocomplete
                fullWidth
                options={filteredAccounts.map(formatAccountOption)}
                value={selectedAccount ? formatAccountOption(selectedAccount) : null}
                onChange={(event, newValue) => {
                  setSelectedAccount(newValue);
                  setWithdrawalForm(prev => ({ ...prev, accountId: newValue?.id || '' }));
                }}
                inputValue={searchTerm}
                onInputChange={(event, newInputValue) => {
                  handleSearch(newInputValue);
                }}
                getOptionLabel={(option) => option.displayName || ''}
                renderInput={(params) => (
                  <TextField
                    {...params}
                    label="Search and Select Account"
                    placeholder="Search by phone number or account number"
                    required
                    InputProps={{
                      ...params.InputProps,
                      startAdornment: (
                        <>
                          <InputAdornment position="start">
                            <SearchIcon />
                          </InputAdornment>
                          {params.InputProps.startAdornment}
                        </>
                      ),
                    }}
                  />
                )}
                renderOption={(props, option) => (
                  <Box component="li" {...props}>
                    <Avatar sx={{ mr: 2, bgcolor: 'primary.main' }}>
                      <PersonIcon />
                    </Avatar>
                    <Box sx={{ flexGrow: 1 }}>
                      <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                        {option.user?.full_name}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        {option.account_number} • {option.user?.phone}
                      </Typography>
                      <Chip
                        label={`Balance: GHS ${option.balance}`}
                        size="small"
                        color="success"
                        sx={{ mt: 0.5 }}
                      />
                    </Box>
                  </Box>
                )}
                noOptionsText="No accounts found"
                loadingText="Loading accounts..."
                clearOnBlur={false}
                selectOnFocus={false}
              />
            </Box>

            {selectedAccount && (
              <Card sx={{ mb: 3, bgcolor: 'grey.50' }}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Selected Account
                  </Typography>
                  <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                    <Avatar sx={{ mr: 2, bgcolor: 'primary.main' }}>
                      <PersonIcon />
                    </Avatar>
                    <Box>
                      <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                        {selectedAccount.user?.full_name}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        {selectedAccount.account_number} • {selectedAccount.user?.phone}
                      </Typography>
                    </Box>
                  </Box>
                  <Chip
                    label={`Available Balance: GHS ${parseFloat(selectedAccount.balance || 0).toFixed(2)}`}
                    color="success"
                    sx={{ fontWeight: 600 }}
                  />
                </CardContent>
              </Card>
            )}

            <TextField
              fullWidth
              label="Withdrawal Amount"
              type="number"
              value={withdrawalForm.amount}
              onChange={(e) => setWithdrawalForm(prev => ({ ...prev, amount: e.target.value }))}
              margin="normal"
              required
              error={isInsufficientBalance()}
              helperText={isInsufficientBalance() ? 'Amount exceeds available balance' : ''}
              inputProps={{ min: 0.01, step: 0.01 }}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    GHS
                  </InputAdornment>
                ),
              }}
              sx={{ mb: 1 }}
            />

            {withdrawalForm.amount && parseFloat(withdrawalForm.amount) > 0 && (
              <Typography 
                variant="body2" 
                color="error" 
                sx={{ 
                  mb: 2, 
                  fontStyle: 'italic',
                  p: 1,
                  backgroundColor: 'error.light',
                  color: 'error.contrastText',
                  borderRadius: 1,
                  fontSize: '0.875rem'
                }}
              >
                {formatAmountInWords(withdrawalForm.amount)}
              </Typography>
            )}

            {isInsufficientBalance() && (
              <Alert severity="warning" sx={{ mb: 2 }} icon={<WarningIcon />}>
                Insufficient balance. Available: GHS {parseFloat(selectedAccount?.balance || 0).toFixed(2)}
              </Alert>
            )}

            <TextField
              fullWidth
              label="Description"
              value={withdrawalForm.description}
              onChange={(e) => setWithdrawalForm(prev => ({ ...prev, description: e.target.value }))}
              margin="normal"
              required
              multiline
              rows={3}
              sx={{ mb: 3 }}
            />

            <Button
              type="submit"
              fullWidth
              variant="contained"
              color="error"
              disabled={processing || !selectedAccount || isInsufficientBalance()}
              sx={{ py: 1.5, fontSize: '1.1rem' }}
              startIcon={<RemoveIcon />}
            >
              {processing ? 'Processing Withdrawal...' : 'Process Withdrawal'}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Transaction Confirmation Dialog */}
      <Dialog open={showConfirmation} onClose={handleCancelWithdrawal} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ bgcolor: 'error.main', color: 'error.contrastText' }}>
          <Box sx={{ display: 'flex', alignItems: 'center' }}>
            <RemoveIcon sx={{ mr: 1 }} />
            Confirm Withdrawal Transaction
          </Box>
        </DialogTitle>
        <DialogContent sx={{ mt: 2 }}>
          <Typography variant="h6" gutterBottom color="error.main">
            Transaction Summary
          </Typography>
          
          <Box sx={{ bgcolor: 'grey.50', p: 2, borderRadius: 1, mb: 2 }}>
            <Typography variant="body1" gutterBottom>
              <strong>Transaction Type:</strong> Cash Withdrawal
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>Account Holder:</strong> {selectedAccount?.user?.full_name}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>Account Number:</strong> {selectedAccount?.account_number}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>Current Balance:</strong> GHS {parseFloat(selectedAccount?.balance || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </Typography>
          </Box>

          <Divider sx={{ my: 2 }} />

          <Box sx={{ bgcolor: 'error.light', p: 2, borderRadius: 1, mb: 2 }}>
            <Typography variant="h6" gutterBottom color="error.main">
              <strong>Amount to Withdraw:</strong> GHS {parseFloat(withdrawalForm.amount || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </Typography>
            <Typography variant="body2" sx={{ fontStyle: 'italic', color: 'error.dark' }}>
              {formatAmountInWords(withdrawalForm.amount)}
            </Typography>
          </Box>

          <Typography variant="body1" gutterBottom>
            <strong>New Balance:</strong> GHS {(parseFloat(selectedAccount?.balance || 0) - parseFloat(withdrawalForm.amount || 0)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </Typography>
          <Typography variant="body1" gutterBottom>
            <strong>Description:</strong> {withdrawalForm.description}
          </Typography>

          <Alert severity="warning" sx={{ mt: 2 }}>
            Please verify all transaction details before authorizing. This action cannot be undone.
          </Alert>
        </DialogContent>
        <DialogActions sx={{ p: 3 }}>
          <Button 
            onClick={handleCancelWithdrawal} 
            variant="outlined" 
            color="error"
            size="large"
          >
            Cancel Transaction
          </Button>
          <Button
            onClick={handleConfirmWithdrawal}
            variant="contained"
            color="error"
            disabled={processing}
            size="large"
            startIcon={processing ? null : <RemoveIcon />}
          >
            {processing ? 'Processing...' : 'Authorize Withdrawal'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default WithdrawalPage;