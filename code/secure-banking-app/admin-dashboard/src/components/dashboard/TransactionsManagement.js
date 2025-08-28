import React, { useState, useEffect } from 'react';
import { useSocket } from '../../context/SocketContext';
import {
  Box,
  Typography,
  Card,
  CardContent,
  TextField,
  Button,
  Alert,
  Grid,
  InputAdornment,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
} from '@mui/material';
import {
  Add as AddIcon,
  Remove as RemoveIcon,
  AccountBalance as AccountIcon,
} from '@mui/icons-material';
import axios from 'axios';

const TransactionsManagement = () => {
  const [depositForm, setDepositForm] = useState({
    accountNumber: '',
    amount: '',
    description: 'Cash deposit',
  });
  const [withdrawalForm, setWithdrawalForm] = useState({
    accountNumber: '',
    amount: '',
    description: 'Cash withdrawal',
  });
  const [transferForm, setTransferForm] = useState({
    fromAccountNumber: '',
    toAccountNumber: '',
    amount: '',
    description: 'Account transfer',
  });
  const [processing, setProcessing] = useState({ deposit: false, withdrawal: false, transfer: false });
  const [alerts, setAlerts] = useState({ deposit: null, withdrawal: null, transfer: null });
  const [accounts, setAccounts] = useState([]);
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
      // Refresh accounts after any transaction
      fetchAccounts();
    }
  }, [transactionNotifications]);

  const fetchAccounts = async () => {
    try {
      const accountsResponse = await axios.get('/api/admin/accounts');
      const accountsData = accountsResponse.data;
      setAccounts(accountsData.accounts || accountsData || []);
    } catch (err) {
      console.error('Error fetching accounts:', err);
    }
  };

  const showAlert = (type, message, severity = 'success') => {
    setAlerts(prev => ({ ...prev, [type]: { message, severity } }));
    setTimeout(() => {
      setAlerts(prev => ({ ...prev, [type]: null }));
    }, 5000);
  };

  const handleDepositSubmit = async (e) => {
    e.preventDefault();
    setProcessing(prev => ({ ...prev, deposit: true }));

    try {
      // Find account by account number from cached accounts
      const account = accounts.find(acc => acc.account_number === depositForm.accountNumber);

      if (!account) {
        throw new Error('Account not found');
      }

      await axios.post(`/api/admin/accounts/${account.id}/deposit`, {
        amount: parseFloat(depositForm.amount),
        reference: depositForm.description,
        notes: depositForm.description,
      });

      showAlert('deposit', `Deposit of GHS ${depositForm.amount} processed successfully!`, 'success');
      setDepositForm({ accountNumber: '', amount: '', description: 'Cash deposit' });
    } catch (err) {
      const message = err.response?.data?.message || err.message || 'Deposit failed';
      showAlert('deposit', message, 'error');
    } finally {
      setProcessing(prev => ({ ...prev, deposit: false }));
    }
  };

  const handleWithdrawalSubmit = async (e) => {
    e.preventDefault();
    setProcessing(prev => ({ ...prev, withdrawal: true }));

    try {
      // Find account by account number from cached accounts
      const account = accounts.find(acc => acc.account_number === withdrawalForm.accountNumber);

      if (!account) {
        throw new Error('Account not found');
      }

      await axios.post(`/api/admin/accounts/${account.id}/withdraw`, {
        amount: parseFloat(withdrawalForm.amount),
        reference: withdrawalForm.description,
        notes: withdrawalForm.description,
      });

      showAlert('withdrawal', `Withdrawal of GHS ${withdrawalForm.amount} processed successfully!`, 'success');
      setWithdrawalForm({ accountNumber: '', amount: '', description: 'Cash withdrawal' });
    } catch (err) {
      const message = err.response?.data?.message || err.message || 'Withdrawal failed';
      showAlert('withdrawal', message, 'error');
    } finally {
      setProcessing(prev => ({ ...prev, withdrawal: false }));
    }
  };

  const handleTransferSubmit = async (e) => {
    e.preventDefault();
    setProcessing(prev => ({ ...prev, transfer: true }));

    try {
      // Find both accounts by account number from cached accounts
      const fromAccount = accounts.find(acc => acc.account_number === transferForm.fromAccountNumber);
      const toAccount = accounts.find(acc => acc.account_number === transferForm.toAccountNumber);

      if (!fromAccount) {
        throw new Error('Source account not found');
      }
      
      if (!toAccount) {
        throw new Error('Destination account not found');
      }

      if (fromAccount.id === toAccount.id) {
        throw new Error('Cannot transfer to the same account');
      }

      // Use the admin transfer endpoint
      await axios.post('/api/admin/accounts/transfer', {
        from_account_id: fromAccount.id,
        to_account_id: toAccount.id,
        amount: parseFloat(transferForm.amount),
        reference: transferForm.description,
        notes: transferForm.description,
      });

      showAlert('transfer', `Transfer of GHS ${transferForm.amount} processed successfully!`, 'success');
      setTransferForm({ fromAccountNumber: '', toAccountNumber: '', amount: '', description: 'Account transfer' });
    } catch (err) {
      const message = err.response?.data?.message || err.message || 'Transfer failed';
      showAlert('transfer', message, 'error');
    } finally {
      setProcessing(prev => ({ ...prev, transfer: false }));
    }
  };

  return (
    <Box>
      <Typography variant="h4" gutterBottom sx={{ fontWeight: 600, mb: 4 }}>
        Process Transactions
      </Typography>

      <Grid container spacing={3}>
        {/* Deposit Form */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
                <AddIcon sx={{ mr: 2, color: 'success.main' }} />
                <Typography variant="h6" sx={{ fontWeight: 600 }}>
                  Deposit Funds
                </Typography>
              </Box>

              {alerts.deposit && (
                <Alert severity={alerts.deposit.severity} sx={{ mb: 3 }}>
                  {alerts.deposit.message}
                </Alert>
              )}

              <form onSubmit={handleDepositSubmit}>
                <FormControl fullWidth margin="normal" required>
                  <InputLabel>Select Account</InputLabel>
                  <Select
                    value={depositForm.accountNumber}
                    label="Select Account"
                    onChange={(e) => setDepositForm(prev => ({ ...prev, accountNumber: e.target.value }))}
                    startAdornment={
                      <InputAdornment position="start">
                        <AccountIcon />
                      </InputAdornment>
                    }
                  >
                    {accounts.map((account) => (
                      <MenuItem key={account.id} value={account.account_number}>
                        {account.account_number} - {account.account_name} 
                        <Box component="span" sx={{ ml: 1, color: 'success.main', fontWeight: 600 }}>
                          (GHS {parseFloat(account.balance).toFixed(2)})
                        </Box>
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>

                <TextField
                  fullWidth
                  label="Amount"
                  type="number"
                  value={depositForm.amount}
                  onChange={(e) => setDepositForm(prev => ({ ...prev, amount: e.target.value }))}
                  margin="normal"
                  required
                  inputProps={{ min: 0, step: 0.01 }}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        GHS
                      </InputAdornment>
                    ),
                  }}
                />

                <TextField
                  fullWidth
                  label="Description"
                  value={depositForm.description}
                  onChange={(e) => setDepositForm(prev => ({ ...prev, description: e.target.value }))}
                  margin="normal"
                  required
                  multiline
                  rows={2}
                />

                <Button
                  type="submit"
                  fullWidth
                  variant="contained"
                  color="success"
                  disabled={processing.deposit}
                  sx={{ mt: 3, py: 1.5 }}
                  startIcon={<AddIcon />}
                >
                  {processing.deposit ? 'Processing...' : 'Process Deposit'}
                </Button>
              </form>
            </CardContent>
          </Card>
        </Grid>

        {/* Withdrawal Form */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
                <RemoveIcon sx={{ mr: 2, color: 'error.main' }} />
                <Typography variant="h6" sx={{ fontWeight: 600 }}>
                  Withdraw Funds
                </Typography>
              </Box>

              {alerts.withdrawal && (
                <Alert severity={alerts.withdrawal.severity} sx={{ mb: 3 }}>
                  {alerts.withdrawal.message}
                </Alert>
              )}

              <form onSubmit={handleWithdrawalSubmit}>
                <FormControl fullWidth margin="normal" required>
                  <InputLabel>Select Account</InputLabel>
                  <Select
                    value={withdrawalForm.accountNumber}
                    label="Select Account"
                    onChange={(e) => setWithdrawalForm(prev => ({ ...prev, accountNumber: e.target.value }))}
                    startAdornment={
                      <InputAdornment position="start">
                        <AccountIcon />
                      </InputAdornment>
                    }
                  >
                    {accounts.map((account) => (
                      <MenuItem key={account.id} value={account.account_number}>
                        {account.account_number} - {account.account_name} 
                        <Box component="span" sx={{ ml: 1, color: 'success.main', fontWeight: 600 }}>
                          (GHS {parseFloat(account.balance).toFixed(2)})
                        </Box>
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>

                <TextField
                  fullWidth
                  label="Amount"
                  type="number"
                  value={withdrawalForm.amount}
                  onChange={(e) => setWithdrawalForm(prev => ({ ...prev, amount: e.target.value }))}
                  margin="normal"
                  required
                  inputProps={{ min: 0, step: 0.01 }}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        GHS
                      </InputAdornment>
                    ),
                  }}
                />

                <TextField
                  fullWidth
                  label="Description"
                  value={withdrawalForm.description}
                  onChange={(e) => setWithdrawalForm(prev => ({ ...prev, description: e.target.value }))}
                  margin="normal"
                  required
                  multiline
                  rows={2}
                />

                <Button
                  type="submit"
                  fullWidth
                  variant="contained"
                  color="error"
                  disabled={processing.withdrawal}
                  sx={{ mt: 3, py: 1.5 }}
                  startIcon={<RemoveIcon />}
                >
                  {processing.withdrawal ? 'Processing...' : 'Process Withdrawal'}
                </Button>
              </form>
            </CardContent>
          </Card>
        </Grid>

        {/* Transfer Form */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
                <AccountIcon sx={{ mr: 2, color: 'primary.main' }} />
                <Typography variant="h6" sx={{ fontWeight: 600 }}>
                  Transfer Funds
                </Typography>
              </Box>

              {alerts.transfer && (
                <Alert severity={alerts.transfer.severity} sx={{ mb: 3 }}>
                  {alerts.transfer.message}
                </Alert>
              )}

              <form onSubmit={handleTransferSubmit}>
                <FormControl fullWidth margin="normal" required>
                  <InputLabel>From Account</InputLabel>
                  <Select
                    value={transferForm.fromAccountNumber}
                    label="From Account"
                    onChange={(e) => setTransferForm(prev => ({ ...prev, fromAccountNumber: e.target.value }))}
                    startAdornment={
                      <InputAdornment position="start">
                        <AccountIcon />
                      </InputAdornment>
                    }
                  >
                    {accounts.map((account) => (
                      <MenuItem key={account.id} value={account.account_number}>
                        {account.account_number} - {account.account_name} 
                        <Box component="span" sx={{ ml: 1, color: 'success.main', fontWeight: 600 }}>
                          (GHS {parseFloat(account.balance).toFixed(2)})
                        </Box>
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>

                <FormControl fullWidth margin="normal" required>
                  <InputLabel>To Account</InputLabel>
                  <Select
                    value={transferForm.toAccountNumber}
                    label="To Account"
                    onChange={(e) => setTransferForm(prev => ({ ...prev, toAccountNumber: e.target.value }))}
                    startAdornment={
                      <InputAdornment position="start">
                        <AccountIcon />
                      </InputAdornment>
                    }
                  >
                    {accounts
                      .filter(account => account.account_number !== transferForm.fromAccountNumber)
                      .map((account) => (
                        <MenuItem key={account.id} value={account.account_number}>
                          {account.account_number} - {account.account_name} 
                          <Box component="span" sx={{ ml: 1, color: 'success.main', fontWeight: 600 }}>
                            (GHS {parseFloat(account.balance).toFixed(2)})
                          </Box>
                        </MenuItem>
                      ))
                    }
                  </Select>
                </FormControl>

                <TextField
                  fullWidth
                  label="Amount"
                  type="number"
                  value={transferForm.amount}
                  onChange={(e) => setTransferForm(prev => ({ ...prev, amount: e.target.value }))}
                  margin="normal"
                  required
                  inputProps={{ min: 0, step: 0.01 }}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        GHS
                      </InputAdornment>
                    ),
                  }}
                />

                <TextField
                  fullWidth
                  label="Description"
                  value={transferForm.description}
                  onChange={(e) => setTransferForm(prev => ({ ...prev, description: e.target.value }))}
                  margin="normal"
                  required
                  multiline
                  rows={2}
                />

                <Button
                  type="submit"
                  fullWidth
                  variant="contained"
                  color="primary"
                  disabled={processing.transfer}
                  sx={{ mt: 3, py: 1.5 }}
                  startIcon={<AccountIcon />}
                >
                  {processing.transfer ? 'Processing...' : 'Process Transfer'}
                </Button>
              </form>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
};

export default TransactionsManagement;