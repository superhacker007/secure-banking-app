import React, { useState, useEffect, useCallback } from 'react';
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
  FormControl,
  RadioGroup,
  FormControlLabel,
  Radio,
  FormLabel,
  Avatar,
  Chip,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Divider,
  Grid,
  Paper,
} from '@mui/material';
import {
  SwapHoriz as TransferIcon,
  Phone as PhoneIcon,
  AccountBalance as AccountIcon,
  Person as PersonIcon,
  Search as SearchIcon,
} from '@mui/icons-material';
import axios from 'axios';
import { formatAmountInWords } from '../utils/numberToWords';

const CustomerTransferPage = () => {
  const [transferForm, setTransferForm] = useState({
    fromAccountId: '',
    searchValue: '',
    searchType: 'account_number',
    amount: '',
    description: '',
  });
  const [myAccounts, setMyAccounts] = useState([]);
  const [selectedFromAccount, setSelectedFromAccount] = useState(null);
  const [destinationAccount, setDestinationAccount] = useState(null);
  const [processing, setProcessing] = useState(false);
  const [searching, setSearching] = useState(false);
  const [alert, setAlert] = useState(null);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const { balanceUpdates, clearBalanceUpdate } = useSocket();

  // Debug effect to monitor showConfirmation state
  useEffect(() => {
    console.log('showConfirmation changed to:', showConfirmation);
  }, [showConfirmation]);

  const fetchMyAccounts = useCallback(async () => {
    try {
      const response = await axios.get('/api/accounts');
      const accounts = response.data.accounts || [];
      setMyAccounts(accounts);
      
      // If a from account was selected, update its balance
      if (selectedFromAccount) {
        const updatedAccount = accounts.find(acc => acc.id === selectedFromAccount.id);
        if (updatedAccount) {
          setSelectedFromAccount(updatedAccount);
        }
      }
    } catch (err) {
      console.error('Error fetching accounts:', err);
    }
  }, [selectedFromAccount]);

  // Fetch user's accounts on component mount
  useEffect(() => {
    fetchMyAccounts();
  }, [fetchMyAccounts]);

  // Handle real-time balance updates
  useEffect(() => {
    if (balanceUpdates.length > 0) {
      fetchMyAccounts();
      // Clear the update after processing
      clearBalanceUpdate();
    }
  }, [balanceUpdates, clearBalanceUpdate, fetchMyAccounts]);

  const showAlert = (message, severity = 'success') => {
    setAlert({ message, severity });
    setTimeout(() => {
      setAlert(null);
    }, 5000);
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setTransferForm(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleFromAccountChange = (e) => {
    const accountId = parseInt(e.target.value);
    const account = myAccounts.find(acc => acc.id === accountId);
    setSelectedFromAccount(account);
    setTransferForm(prev => ({
      ...prev,
      fromAccountId: accountId
    }));
  };

  const handleSearchAccount = async (searchValue = null, searchType = null, silent = false) => {
    const valueToSearch = searchValue || transferForm.searchValue.trim();
    const typeToSearch = searchType || transferForm.searchType;
    
    if (!valueToSearch) {
      if (!silent) {
        showAlert('Please enter an account number or phone number to search', 'error');
      }
      return;
    }

    setSearching(true);
    if (!silent) {
      setDestinationAccount(null);
    }

    try {
      const response = await axios.post('/api/transactions/lookup-account', {
        search_value: valueToSearch,
        search_type: typeToSearch
      });

      setDestinationAccount(response.data.account);
      if (!silent) {
        showAlert(`Account found: ${response.data.account.owner.full_name}`, 'success');
      }
    } catch (err) {
      const message = err.response?.data?.message || 'Account lookup failed';
      if (!silent) {
        showAlert(message, 'error');
      }
      setDestinationAccount(null);
    } finally {
      setSearching(false);
    }
  };

  // Auto-search when account number is complete (10 digits)
  const handleSearchInputChange = (e) => {
    const { name, value } = e.target;
    const newFormState = {
      ...transferForm,
      [name]: value
    };
    
    setTransferForm(newFormState);

    // Clear destination account when search value changes
    if (name === 'searchValue') {
      setDestinationAccount(null);
      
      // Auto-search for account numbers when 10 digits are entered
      if (newFormState.searchType === 'account_number' && value.length === 10 && /^\d{10}$/.test(value)) {
        console.log('Auto-searching for account:', value);
        handleSearchAccount(value, 'account_number', true);
      }
      // Auto-search for phone numbers when they look complete
      else if (newFormState.searchType === 'phone' && (value.length === 10 || value.length === 13) && /^(\+233|0)\d{9}$/.test(value)) {
        console.log('Auto-searching for phone:', value);
        handleSearchAccount(value, 'phone', true);
      }
    }
  };

  const handleTransferSubmit = (e) => {
    e.preventDefault();
    console.log('handleTransferSubmit called');

    if (!selectedFromAccount) {
      console.log('No selected from account');
      showAlert('Please select your account to transfer from', 'error');
      return;
    }

    if (!destinationAccount) {
      console.log('No destination account');
      showAlert('Please search and select a destination account', 'error');
      return;
    }

    if (!transferForm.amount || parseFloat(transferForm.amount) <= 0) {
      console.log('Invalid amount');
      showAlert('Please enter a valid amount', 'error');
      return;
    }

    if (!transferForm.description.trim()) {
      console.log('No description');
      showAlert('Please enter a description', 'error');
      return;
    }

    const amount = parseFloat(transferForm.amount);
    const fee = 2.00; // Fixed transfer fee
    const total = amount + fee;

    if (total > selectedFromAccount.available_balance) {
      console.log('Insufficient funds');
      showAlert(`Insufficient funds. Available balance: GHS ${selectedFromAccount.available_balance}`, 'error');
      return;
    }

    console.log('All validations passed, showing confirmation dialog');
    setShowConfirmation(true);
  };

  const handleConfirmTransfer = async () => {
    setProcessing(true);
    setShowConfirmation(false);

    try {
      await axios.post('/api/transactions/transfer', {
        from_account_id: selectedFromAccount.id,
        to_account_number: destinationAccount.account_number,
        amount: parseFloat(transferForm.amount),
        description: transferForm.description,
        notes: transferForm.description
      });

      showAlert(
        `Transfer of GHS ${transferForm.amount} completed successfully to ${destinationAccount.owner.full_name}!`,
        'success'
      );

      // Reset form
      setTransferForm({
        fromAccountId: '',
        searchValue: '',
        searchType: 'account_number',
        amount: '',
        description: '',
      });
      setSelectedFromAccount(null);
      setDestinationAccount(null);
      fetchMyAccounts();
    } catch (err) {
      const message = err.response?.data?.message || err.message || 'Transfer failed';
      showAlert(message, 'error');
    } finally {
      setProcessing(false);
    }
  };

  const handleCancelTransfer = () => {
    console.log('Transfer cancelled');
    setShowConfirmation(false);
  };

  const isInsufficientBalance = () => {
    if (!selectedFromAccount || !transferForm.amount) return false;
    const amount = parseFloat(transferForm.amount);
    const fee = 2.00;
    const total = amount + fee;
    return total > selectedFromAccount.available_balance;
  };

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 4 }}>
        <Avatar sx={{ bgcolor: 'primary.main', mr: 2 }}>
          <TransferIcon />
        </Avatar>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          Send Money
        </Typography>
      </Box>

      <Grid container spacing={3}>
        {/* Transfer Form */}
        <Grid item xs={12} md={8}>
          <Card>
            <CardContent sx={{ p: 4 }}>
              {alert && (
                <Alert severity={alert.severity} sx={{ mb: 3 }}>
                  {alert.message}
                </Alert>
              )}

              <form onSubmit={handleTransferSubmit}>
                {/* From Account Selection */}
                <FormControl fullWidth sx={{ mb: 3 }}>
                  <Typography variant="h6" sx={{ mb: 2 }}>
                    Transfer From
                  </Typography>
                  <TextField
                    select
                    label="Select your account"
                    name="fromAccountId"
                    value={transferForm.fromAccountId}
                    onChange={handleFromAccountChange}
                    required
                    SelectProps={{ native: true }}
                  >
                    <option value="">Choose account...</option>
                    {myAccounts.map((account) => (
                      <option key={account.id} value={account.id}>
                        {account.account_number} - {account.account_name} (GHS {account.available_balance})
                      </option>
                    ))}
                  </TextField>
                </FormControl>

                {/* Account Search Section */}
                <Box sx={{ mb: 4 }}>
                  <Typography variant="h6" sx={{ mb: 2 }}>
                    Transfer To
                  </Typography>
                  
                  {/* Search Type Selection */}
                  <FormControl sx={{ mb: 2 }}>
                    <FormLabel>Search by:</FormLabel>
                    <RadioGroup
                      row
                      name="searchType"
                      value={transferForm.searchType}
                      onChange={handleInputChange}
                    >
                      <FormControlLabel
                        value="account_number"
                        control={<Radio />}
                        label="Account Number"
                      />
                      <FormControlLabel
                        value="phone"
                        control={<Radio />}
                        label="Phone Number"
                      />
                    </RadioGroup>
                  </FormControl>

                  {/* Search Input */}
                  <Box sx={{ display: 'flex', gap: 2, mb: 2 }}>
                    <TextField
                      fullWidth
                      label={transferForm.searchType === 'phone' ? 'Phone Number' : 'Account Number'}
                      name="searchValue"
                      value={transferForm.searchValue}
                      onChange={handleSearchInputChange}
                      placeholder={
                        transferForm.searchType === 'phone' 
                          ? 'e.g., +233244123456 or 0244123456'
                          : 'e.g., 1234567890'
                      }
                      InputProps={{
                        startAdornment: (
                          <InputAdornment position="start">
                            {transferForm.searchType === 'phone' ? <PhoneIcon /> : <AccountIcon />}
                          </InputAdornment>
                        ),
                      }}
                    />
                    <Button
                      variant="contained"
                      onClick={handleSearchAccount}
                      disabled={searching || !transferForm.searchValue.trim()}
                      startIcon={<SearchIcon />}
                      sx={{ minWidth: '120px' }}
                    >
                      {searching ? 'Searching...' : 'Search'}
                    </Button>
                  </Box>

                  {/* Quick Account Name Display */}
                  {destinationAccount && (
                    <Box sx={{ mb: 2, p: 1, bgcolor: 'info.light', borderRadius: 1 }}>
                      <Typography variant="body2" sx={{ fontWeight: 600, color: 'info.dark' }}>
                        ✓ {destinationAccount.owner.full_name}
                      </Typography>
                    </Box>
                  )}

                  {/* Destination Account Display */}
                  {destinationAccount && (
                    <Paper sx={{ p: 3, bgcolor: 'success.light', color: 'success.contrastText' }}>
                      <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                        <PersonIcon sx={{ mr: 1 }} />
                        <Typography variant="h6">
                          {destinationAccount.owner.full_name}
                        </Typography>
                      </Box>
                      <Typography variant="body2" sx={{ mb: 1 }}>
                        <strong>Account:</strong> {destinationAccount.account_number} - {destinationAccount.account_name}
                      </Typography>
                      <Typography variant="body2" sx={{ mb: 1 }}>
                        <strong>Phone:</strong> {destinationAccount.owner.phone}
                      </Typography>
                      <Typography variant="body2">
                        <strong>Type:</strong> {destinationAccount.account_type} ({destinationAccount.currency})
                      </Typography>
                    </Paper>
                  )}
                </Box>

                {/* Transfer Amount */}
                <TextField
                  fullWidth
                  label="Amount to Transfer"
                  name="amount"
                  type="number"
                  value={transferForm.amount}
                  onChange={handleInputChange}
                  required
                  inputProps={{ 
                    min: '0.01', 
                    step: '0.01',
                    max: selectedFromAccount?.available_balance || '999999'
                  }}
                  InputProps={{
                    startAdornment: <InputAdornment position="start">GHS</InputAdornment>,
                  }}
                  error={isInsufficientBalance()}
                  helperText={
                    isInsufficientBalance() 
                      ? `Insufficient balance. Available: GHS ${selectedFromAccount?.available_balance || 0}`
                      : selectedFromAccount 
                        ? `Available balance: GHS ${selectedFromAccount.available_balance}. Fee: GHS 2.00`
                        : ''
                  }
                  sx={{ mb: 3 }}
                />

                {/* Amount in Words */}
                {transferForm.amount && (
                  <Box sx={{ mb: 3, p: 2, bgcolor: 'grey.100', borderRadius: 1 }}>
                    <Typography variant="body2" color="text.secondary">
                      Amount in words: <strong>{formatAmountInWords(transferForm.amount)}</strong>
                    </Typography>
                  </Box>
                )}

                {/* Transfer Description */}
                <TextField
                  fullWidth
                  label="Description / Purpose"
                  name="description"
                  value={transferForm.description}
                  onChange={handleInputChange}
                  required
                  multiline
                  rows={3}
                  placeholder="e.g., Payment for services, Gift, etc."
                  sx={{ mb: 4 }}
                />

                {/* Submit Button */}
                <Button
                  type="submit"
                  variant="contained"
                  size="large"
                  fullWidth
                  disabled={processing || !selectedFromAccount || !destinationAccount || !transferForm.amount || isInsufficientBalance()}
                  startIcon={<TransferIcon />}
                  sx={{ py: 1.5 }}
                >
                  {processing ? 'Processing...' : 'Send Money'}
                </Button>
              </form>
            </CardContent>
          </Card>
        </Grid>

        {/* Transfer Summary */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" sx={{ mb: 2 }}>
                Transfer Summary
              </Typography>
              
              {selectedFromAccount && (
                <Box sx={{ mb: 2 }}>
                  <Typography variant="subtitle2" color="text.secondary">
                    From Account
                  </Typography>
                  <Typography variant="body2">
                    {selectedFromAccount.account_number}
                  </Typography>
                  <Typography variant="body2">
                    {selectedFromAccount.account_name}
                  </Typography>
                  <Chip 
                    label={`Balance: GHS ${selectedFromAccount.available_balance}`} 
                    color="primary" 
                    size="small"
                    sx={{ mt: 1 }}
                  />
                </Box>
              )}

              {destinationAccount && (
                <Box sx={{ mb: 2 }}>
                  <Typography variant="subtitle2" color="text.secondary">
                    To Account
                  </Typography>
                  <Typography variant="body2">
                    {destinationAccount.owner.full_name}
                  </Typography>
                  <Typography variant="body2">
                    {destinationAccount.account_number}
                  </Typography>
                </Box>
              )}

              {transferForm.amount && (
                <Box>
                  <Divider sx={{ my: 2 }} />
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                    <Typography variant="body2">Transfer Amount:</Typography>
                    <Typography variant="body2">GHS {transferForm.amount}</Typography>
                  </Box>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                    <Typography variant="body2">Transfer Fee:</Typography>
                    <Typography variant="body2">GHS 2.00</Typography>
                  </Box>
                  <Divider sx={{ my: 1 }} />
                  <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
                    <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                      Total Debit:
                    </Typography>
                    <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                      GHS {(parseFloat(transferForm.amount || 0) + 2.00).toFixed(2)}
                    </Typography>
                  </Box>
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Confirmation Dialog */}
      <Dialog open={showConfirmation} onClose={handleCancelTransfer} maxWidth="sm" fullWidth>
        <DialogTitle>
          <Box sx={{ display: 'flex', alignItems: 'center' }}>
            <TransferIcon sx={{ mr: 1, color: 'primary.main' }} />
            Confirm Money Transfer
          </Box>
        </DialogTitle>
        <DialogContent>
          <Box sx={{ mb: 3 }}>
            <Alert severity="info" sx={{ mb: 3 }}>
              Please verify all details before confirming this transfer. This action cannot be undone.
            </Alert>
            
            <Typography variant="h6" sx={{ mb: 2, color: 'primary.main' }}>
              Transfer Details
            </Typography>
            
            {/* From Account Details */}
            <Box sx={{ mb: 3, p: 2, bgcolor: 'grey.50', borderRadius: 1 }}>
              <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                From Account
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Account:</strong> {selectedFromAccount?.account_number}
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Name:</strong> {selectedFromAccount?.account_name}
              </Typography>
              <Typography variant="body1">
                <strong>Current Balance:</strong> GHS {selectedFromAccount?.available_balance}
              </Typography>
            </Box>

            {/* To Account Details */}
            <Box sx={{ mb: 3, p: 2, bgcolor: 'success.light', borderRadius: 1 }}>
              <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                To Account
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Recipient:</strong> {destinationAccount?.owner.full_name}
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Account:</strong> {destinationAccount?.account_number}
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Phone:</strong> {destinationAccount?.owner.phone}
              </Typography>
              <Typography variant="body1">
                <strong>Bank:</strong> Community One Bank
              </Typography>
            </Box>

            {/* Transaction Details */}
            <Box sx={{ p: 2, bgcolor: 'warning.light', borderRadius: 1 }}>
              <Typography variant="body1" gutterBottom>
                <strong>Amount:</strong> GHS {transferForm.amount}
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Fee:</strong> GHS 2.00
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Total to be debited:</strong> GHS {(parseFloat(transferForm.amount) + 2.00).toFixed(2)}
              </Typography>
              <Typography variant="body1" gutterBottom>
                <strong>Description:</strong> {transferForm.description}
              </Typography>
              <Typography variant="body2" sx={{ fontStyle: 'italic', mt: 1 }}>
                {formatAmountInWords(transferForm.amount)}
              </Typography>
            </Box>
          </Box>
        </DialogContent>
        <DialogActions sx={{ p: 3 }}>
          <Button onClick={handleCancelTransfer} disabled={processing}>
            Cancel
          </Button>
          <Button
            onClick={handleConfirmTransfer}
            variant="contained"
            disabled={processing}
            startIcon={<TransferIcon />}
            sx={{ minWidth: '120px' }}
          >
            {processing ? 'Processing...' : 'Confirm Transfer'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default CustomerTransferPage;