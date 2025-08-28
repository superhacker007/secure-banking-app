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
  Divider,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
} from '@mui/material';
import {
  SwapHoriz as TransferIcon,
  Person as PersonIcon,
  Search as SearchIcon,
  Warning as WarningIcon,
  ArrowDownward as ArrowIcon,
} from '@mui/icons-material';
import axios from 'axios';
import { formatAmountInWords } from '../utils/numberToWords';

const TransferPage = () => {
  const navigate = useNavigate();
  const [transferForm, setTransferForm] = useState({
    fromAccountId: '',
    toAccountId: '',
    amount: '',
    description: 'Account transfer',
  });
  const [processing, setProcessing] = useState(false);
  const [alert, setAlert] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [filteredFromAccounts, setFilteredFromAccounts] = useState([]);
  const [filteredToAccounts, setFilteredToAccounts] = useState([]);
  const [fromSearchTerm, setFromSearchTerm] = useState('');
  const [toSearchTerm, setToSearchTerm] = useState('');
  const [fromAccount, setFromAccount] = useState(null);
  const [toAccount, setToAccount] = useState(null);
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
      setFilteredFromAccounts(accountsList);
      setFilteredToAccounts(accountsList);
    } catch (err) {
      console.error('Error fetching accounts:', err);
    }
  };

  const handleFromSearch = (searchValue) => {
    setFromSearchTerm(searchValue);
    filterAccounts(searchValue, 'from');
  };

  const handleToSearch = (searchValue) => {
    setToSearchTerm(searchValue);
    filterAccounts(searchValue, 'to');
  };

  const filterAccounts = (searchValue, type) => {
    let accountsToFilter = accounts;
    
    // Exclude the selected from account from to account options
    if (type === 'to' && fromAccount) {
      accountsToFilter = accounts.filter(account => account.id !== fromAccount.id);
    }
    
    // Exclude the selected to account from from account options
    if (type === 'from' && toAccount) {
      accountsToFilter = accounts.filter(account => account.id !== toAccount.id);
    }
    
    if (!searchValue) {
      if (type === 'from') {
        setFilteredFromAccounts(accountsToFilter);
      } else {
        setFilteredToAccounts(accountsToFilter);
      }
      return;
    }

    const filtered = accountsToFilter.filter(account => {
      const searchLower = searchValue.toLowerCase();
      
      return (
        account.account_number?.toString().toLowerCase().includes(searchLower) ||
        account.account_name?.toLowerCase().includes(searchLower) ||
        account.user?.phone?.toString().includes(searchValue)
      );
    });
    
    if (type === 'from') {
      setFilteredFromAccounts(filtered);
    } else {
      setFilteredToAccounts(filtered);
    }
  };

  const showAlert = (message, severity = 'success') => {
    setAlert({ message, severity });
    setTimeout(() => {
      setAlert(null);
    }, 5000);
  };

  const handleTransferSubmit = (e) => {
    e.preventDefault();
    if (!fromAccount || !toAccount) {
      showAlert('Please select both from and to accounts', 'error');
      return;
    }

    if (fromAccount.id === toAccount.id) {
      showAlert('Cannot transfer to the same account', 'error');
      return;
    }

    if (!transferForm.amount || parseFloat(transferForm.amount) <= 0) {
      showAlert('Please enter a valid amount', 'error');
      return;
    }

    const amount = parseFloat(transferForm.amount);
    const availableBalance = parseFloat(fromAccount.balance || 0);

    if (amount > availableBalance) {
      showAlert('Transfer amount exceeds available balance', 'error');
      return;
    }

    setShowConfirmation(true);
  };

  const handleConfirmTransfer = async () => {
    setProcessing(true);
    setShowConfirmation(false);

    try {
      await axios.post('/api/admin/accounts/transfer', {
        from_account_id: fromAccount.id,
        to_account_id: toAccount.id,
        amount: parseFloat(transferForm.amount),
        reference: transferForm.description,
        notes: transferForm.description,
      });

      showAlert(`Transfer of GHS ${transferForm.amount} processed successfully from ${fromAccount.user?.full_name} to ${toAccount.user?.full_name}!`, 'success');
      setTransferForm({ fromAccountId: '', toAccountId: '', amount: '', description: 'Account transfer' });
      setFromAccount(null);
      setToAccount(null);
      setFromSearchTerm('');
      setToSearchTerm('');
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
      
      const message = err.response?.data?.message || err.message || 'Transfer failed';
      showAlert(message, 'error');
    } finally {
      setProcessing(false);
    }
  };

  const handleCancelTransfer = () => {
    setShowConfirmation(false);
  };

  const formatAccountOption = (account) => {
    if (!account) return '';
    const ownerName = account.user 
      ? account.user.full_name
      : account.account_name;
    
    return {
      ...account,
      displayName: `${account.account_number} - ${ownerName}`,
      balance: parseFloat(account.balance || 0).toFixed(2)
    };
  };

  const isInsufficientBalance = () => {
    if (!fromAccount || !transferForm.amount) return false;
    return parseFloat(transferForm.amount) > parseFloat(fromAccount.balance || 0);
  };

  const renderAccountOption = (props, option) => (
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
  );

  const renderAccountCard = (account, title, color) => (
    <Card sx={{ mb: 3, bgcolor: 'grey.50' }}>
      <CardContent>
        <Typography variant="h6" gutterBottom color={color}>
          {title}
        </Typography>
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
          <Avatar sx={{ mr: 2, bgcolor: color }}>
            <PersonIcon />
          </Avatar>
          <Box>
            <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
              {account.user?.full_name}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {account.account_number} • {account.user?.phone}
            </Typography>
          </Box>
        </Box>
        <Chip
          label={`Balance: GHS ${parseFloat(account.balance || 0).toFixed(2)}`}
          color="success"
          sx={{ fontWeight: 600 }}
        />
      </CardContent>
    </Card>
  );

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 4 }}>
        <Avatar sx={{ bgcolor: 'primary.main', mr: 2 }}>
          <TransferIcon />
        </Avatar>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          Process Transfer
        </Typography>
      </Box>

      <Card sx={{ maxWidth: 700, mx: 'auto' }}>
        <CardContent sx={{ p: 4 }}>
          {alert && (
            <Alert severity={alert.severity} sx={{ mb: 3 }}>
              {alert.message}
            </Alert>
          )}

          <form onSubmit={handleTransferSubmit}>
            {/* From Account Selection */}
            <Box sx={{ mb: 3 }}>
              <Typography variant="h6" gutterBottom color="error.main">
                From Account (Debit)
              </Typography>
              <Autocomplete
                fullWidth
                options={filteredFromAccounts.map(formatAccountOption)}
                value={fromAccount ? formatAccountOption(fromAccount) : null}
                onChange={(event, newValue) => {
                  setFromAccount(newValue);
                  setTransferForm(prev => ({ ...prev, fromAccountId: newValue?.id || '' }));
                  // Update to account options to exclude selected from account
                  if (newValue) {
                    setFilteredToAccounts(accounts.filter(acc => acc.id !== newValue.id));
                  }
                }}
                inputValue={fromSearchTerm}
                onInputChange={(event, newInputValue) => {
                  handleFromSearch(newInputValue);
                }}
                getOptionLabel={(option) => option.displayName || ''}
                renderInput={(params) => (
                  <TextField
                    {...params}
                    label="Search and Select From Account"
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
                renderOption={renderAccountOption}
                noOptionsText="No accounts found"
                clearOnBlur={false}
                selectOnFocus={false}
              />
            </Box>

            {fromAccount && renderAccountCard(fromAccount, "From Account (Debit)", "error.main")}

            <Box sx={{ display: 'flex', justifyContent: 'center', my: 2 }}>
              <Avatar sx={{ bgcolor: 'grey.300' }}>
                <ArrowIcon />
              </Avatar>
            </Box>

            {/* To Account Selection */}
            <Box sx={{ mb: 3 }}>
              <Typography variant="h6" gutterBottom color="success.main">
                To Account (Credit)
              </Typography>
              <Autocomplete
                fullWidth
                options={filteredToAccounts.map(formatAccountOption)}
                value={toAccount ? formatAccountOption(toAccount) : null}
                onChange={(event, newValue) => {
                  setToAccount(newValue);
                  setTransferForm(prev => ({ ...prev, toAccountId: newValue?.id || '' }));
                  // Update from account options to exclude selected to account
                  if (newValue) {
                    setFilteredFromAccounts(accounts.filter(acc => acc.id !== newValue.id));
                  }
                }}
                inputValue={toSearchTerm}
                onInputChange={(event, newInputValue) => {
                  handleToSearch(newInputValue);
                }}
                getOptionLabel={(option) => option.displayName || ''}
                renderInput={(params) => (
                  <TextField
                    {...params}
                    label="Search and Select To Account"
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
                renderOption={renderAccountOption}
                noOptionsText="No accounts found"
                clearOnBlur={false}
                selectOnFocus={false}
              />
            </Box>

            {toAccount && renderAccountCard(toAccount, "To Account (Credit)", "success.main")}

            <Divider sx={{ my: 3 }} />

            <TextField
              fullWidth
              label="Transfer Amount"
              type="number"
              value={transferForm.amount}
              onChange={(e) => setTransferForm(prev => ({ ...prev, amount: e.target.value }))}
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

            {transferForm.amount && parseFloat(transferForm.amount) > 0 && (
              <Typography 
                variant="body2" 
                color="primary" 
                sx={{ 
                  mb: 2, 
                  fontStyle: 'italic',
                  p: 1,
                  backgroundColor: 'primary.light',
                  color: 'primary.contrastText',
                  borderRadius: 1,
                  fontSize: '0.875rem'
                }}
              >
                {formatAmountInWords(transferForm.amount)}
              </Typography>
            )}

            {isInsufficientBalance() && (
              <Alert severity="warning" sx={{ mb: 2 }} icon={<WarningIcon />}>
                Insufficient balance. Available: GHS {parseFloat(fromAccount?.balance || 0).toFixed(2)}
              </Alert>
            )}

            <TextField
              fullWidth
              label="Description"
              value={transferForm.description}
              onChange={(e) => setTransferForm(prev => ({ ...prev, description: e.target.value }))}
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
              color="primary"
              disabled={processing || !fromAccount || !toAccount || isInsufficientBalance()}
              sx={{ py: 1.5, fontSize: '1.1rem' }}
              startIcon={<TransferIcon />}
            >
              {processing ? 'Processing Transfer...' : 'Process Transfer'}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Transaction Confirmation Dialog */}
      <Dialog open={showConfirmation} onClose={handleCancelTransfer} maxWidth="md" fullWidth>
        <DialogTitle sx={{ bgcolor: 'primary.main', color: 'primary.contrastText' }}>
          <Box sx={{ display: 'flex', alignItems: 'center' }}>
            <TransferIcon sx={{ mr: 1 }} />
            Confirm Transfer Transaction
          </Box>
        </DialogTitle>
        <DialogContent sx={{ mt: 2 }}>
          <Typography variant="h6" gutterBottom color="primary.main">
            Transaction Summary
          </Typography>
          
          <Box sx={{ bgcolor: 'grey.50', p: 2, borderRadius: 1, mb: 2 }}>
            <Typography variant="body1" gutterBottom>
              <strong>Transaction Type:</strong> Account Transfer
            </Typography>
          </Box>

          <Divider sx={{ my: 2 }} />

          {/* From Account Details */}
          <Typography variant="h6" gutterBottom color="error.main">
            From Account (Debit)
          </Typography>
          <Box sx={{ bgcolor: 'error.light', p: 2, borderRadius: 1, mb: 2 }}>
            <Typography variant="body1" gutterBottom>
              <strong>Account Holder:</strong> {fromAccount?.user?.full_name}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>Account Number:</strong> {fromAccount?.account_number}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>Current Balance:</strong> GHS {parseFloat(fromAccount?.balance || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>New Balance After Transfer:</strong> GHS {(parseFloat(fromAccount?.balance || 0) - parseFloat(transferForm.amount || 0)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </Typography>
          </Box>

          {/* To Account Details */}
          <Typography variant="h6" gutterBottom color="success.main">
            To Account (Credit)
          </Typography>
          <Box sx={{ bgcolor: 'success.light', p: 2, borderRadius: 1, mb: 2 }}>
            <Typography variant="body1" gutterBottom>
              <strong>Account Holder:</strong> {toAccount?.user?.full_name}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>Account Number:</strong> {toAccount?.account_number}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>Current Balance:</strong> GHS {parseFloat(toAccount?.balance || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </Typography>
            <Typography variant="body1" gutterBottom>
              <strong>New Balance After Transfer:</strong> GHS {(parseFloat(toAccount?.balance || 0) + parseFloat(transferForm.amount || 0)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </Typography>
          </Box>

          <Divider sx={{ my: 2 }} />

          <Box sx={{ bgcolor: 'primary.light', p: 2, borderRadius: 1, mb: 2 }}>
            <Typography variant="h6" gutterBottom color="primary.main">
              <strong>Transfer Amount:</strong> GHS {parseFloat(transferForm.amount || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </Typography>
            <Typography variant="body2" sx={{ fontStyle: 'italic', color: 'primary.dark' }}>
              {formatAmountInWords(transferForm.amount)}
            </Typography>
          </Box>

          <Typography variant="body1" gutterBottom>
            <strong>Description:</strong> {transferForm.description}
          </Typography>

          <Alert severity="info" sx={{ mt: 2 }}>
            Please verify all transaction details before authorizing. This action cannot be undone.
          </Alert>
        </DialogContent>
        <DialogActions sx={{ p: 3 }}>
          <Button 
            onClick={handleCancelTransfer} 
            variant="outlined" 
            color="error"
            size="large"
          >
            Cancel Transaction
          </Button>
          <Button
            onClick={handleConfirmTransfer}
            variant="contained"
            color="primary"
            disabled={processing}
            size="large"
            startIcon={processing ? null : <TransferIcon />}
          >
            {processing ? 'Processing...' : 'Authorize Transfer'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default TransferPage;