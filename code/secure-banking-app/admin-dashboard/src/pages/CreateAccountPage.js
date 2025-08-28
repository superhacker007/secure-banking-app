import React, { useState, useEffect } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  TextField,
  Button,
  Alert,
  MenuItem,
  Grid,
  InputAdornment,
  Avatar,
  FormControl,
  InputLabel,
  Select,
  Autocomplete,
  Chip,
  Divider,
} from '@mui/material';
import {
  AccountBalance as AccountIcon,
  Person as PersonIcon,
  Search as SearchIcon,
  Add as AddIcon,
} from '@mui/icons-material';
import axios from 'axios';
import { formatAmountInWords } from '../utils/numberToWords';

const CreateAccountPage = () => {
  const [formData, setFormData] = useState({
    user_id: '',
    account_type: 'savings',
    account_name: '',
    initial_deposit: '',
    currency: 'GHS',
  });
  const [processing, setProcessing] = useState(false);
  const [alert, setAlert] = useState(null);
  const [customers, setCustomers] = useState([]);
  const [filteredCustomers, setFilteredCustomers] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCustomer, setSelectedCustomer] = useState(null);

  const accountTypes = [
    { value: 'savings', label: 'Savings Account' },
    { value: 'checking', label: 'Checking Account' },
    { value: 'business', label: 'Business Account' },
  ];

  // Fetch customers on component mount
  useEffect(() => {
    fetchCustomers();
  }, []);

  const fetchCustomers = async () => {
    try {
      const response = await axios.get('/api/admin/users?per_page=100');
      const customersList = response.data.users.filter(user => user.role === 'user' && user.is_verified);
      setCustomers(customersList);
      setFilteredCustomers(customersList);
    } catch (err) {
      console.error('Error fetching customers:', err);
    }
  };

  const handleSearch = (searchValue) => {
    setSearchTerm(searchValue);
    
    if (!searchValue) {
      setFilteredCustomers(customers);
      return;
    }

    const filtered = customers.filter(customer => {
      const searchLower = searchValue.toLowerCase();
      const fullName = `${customer.first_name} ${customer.last_name}`.toLowerCase();
      
      return (
        fullName.includes(searchLower) ||
        customer.email.toLowerCase().includes(searchLower) ||
        customer.phone.toString().includes(searchValue)
      );
    });
    
    setFilteredCustomers(filtered);
  };

  const formatCustomerOption = (customer) => {
    if (!customer) return '';
    
    return {
      ...customer,
      displayName: `${customer.first_name} ${customer.last_name} - ${customer.email}`,
      fullName: `${customer.first_name} ${customer.last_name}`
    };
  };

  const showAlert = (message, severity = 'success') => {
    setAlert({ message, severity });
    setTimeout(() => {
      setAlert(null);
    }, 8000);
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));

    // Auto-generate account name when customer or account type changes
    if (name === 'account_type' && selectedCustomer) {
      const accountTypeLabel = accountTypes.find(type => type.value === value)?.label || value;
      setFormData(prev => ({
        ...prev,
        account_name: `${selectedCustomer.first_name} ${selectedCustomer.last_name} - ${accountTypeLabel}`
      }));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setProcessing(true);

    try {
      const response = await axios.post('/api/admin/accounts/create-for-customer', {
        ...formData,
        initial_deposit: parseFloat(formData.initial_deposit) || 0
      });

      showAlert(
        `Account created successfully for ${response.data.customer.full_name}! Account Number: ${response.data.account.account_number}`,
        'success'
      );

      // Reset form
      setFormData({
        user_id: '',
        account_type: 'savings',
        account_name: '',
        initial_deposit: '',
        currency: 'GHS',
      });
      setSelectedCustomer(null);
      setSearchTerm('');
    } catch (err) {
      const message = err.response?.data?.message || err.message || 'Account creation failed';
      showAlert(message, 'error');
    } finally {
      setProcessing(false);
    }
  };

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 4 }}>
        <Avatar sx={{ bgcolor: 'success.main', mr: 2 }}>
          <AddIcon />
        </Avatar>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          Create Additional Account
        </Typography>
      </Box>

      <Card sx={{ maxWidth: 700, mx: 'auto' }}>
        <CardContent sx={{ p: 4 }}>
          {alert && (
            <Alert severity={alert.severity} sx={{ mb: 3 }}>
              {alert.message}
            </Alert>
          )}

          <form onSubmit={handleSubmit}>
            {/* Customer Selection */}
            <Typography variant="h6" gutterBottom color="primary.main" sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
              <PersonIcon sx={{ mr: 1 }} />
              Select Customer
            </Typography>

            <Box sx={{ mb: 3 }}>
              <Autocomplete
                fullWidth
                options={filteredCustomers.map(formatCustomerOption)}
                value={selectedCustomer ? formatCustomerOption(selectedCustomer) : null}
                onChange={(event, newValue) => {
                  setSelectedCustomer(newValue);
                  setFormData(prev => ({ 
                    ...prev, 
                    user_id: newValue?.id || '',
                    account_name: newValue ? `${newValue.first_name} ${newValue.last_name} - ${accountTypes.find(type => type.value === prev.account_type)?.label}` : ''
                  }));
                }}
                inputValue={searchTerm}
                onInputChange={(event, newInputValue) => {
                  handleSearch(newInputValue);
                }}
                getOptionLabel={(option) => option.displayName || ''}
                renderInput={(params) => (
                  <TextField
                    {...params}
                    label="Search and Select Customer"
                    placeholder="Search by name, email or phone number"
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
                        {option.fullName}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        {option.email} • {option.phone}
                      </Typography>
                      <Box sx={{ mt: 0.5 }}>
                        <Chip
                          label={`KYC: ${option.kyc_status}`}
                          size="small"
                          color={option.kyc_status === 'approved' ? 'success' : 'warning'}
                          sx={{ mr: 1 }}
                        />
                        <Chip
                          label={option.is_verified ? 'Verified' : 'Unverified'}
                          size="small"
                          color={option.is_verified ? 'success' : 'error'}
                        />
                      </Box>
                    </Box>
                  </Box>
                )}
                noOptionsText="No customers found"
                clearOnBlur={false}
                selectOnFocus={false}
              />
            </Box>

            {selectedCustomer && (
              <Card sx={{ mb: 3, bgcolor: 'grey.50' }}>
                <CardContent>
                  <Typography variant="h6" gutterBottom>
                    Selected Customer
                  </Typography>
                  <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                    <Avatar sx={{ mr: 2, bgcolor: 'primary.main' }}>
                      <PersonIcon />
                    </Avatar>
                    <Box>
                      <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                        {selectedCustomer.fullName}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        {selectedCustomer.email} • {selectedCustomer.phone}
                      </Typography>
                    </Box>
                  </Box>
                  <Box>
                    <Chip
                      label={`KYC: ${selectedCustomer.kyc_status}`}
                      color={selectedCustomer.kyc_status === 'approved' ? 'success' : 'warning'}
                      sx={{ mr: 1 }}
                    />
                    <Chip
                      label={selectedCustomer.is_verified ? 'Verified' : 'Unverified'}
                      color={selectedCustomer.is_verified ? 'success' : 'error'}
                    />
                  </Box>
                </CardContent>
              </Card>
            )}

            <Divider sx={{ my: 3 }} />

            {/* Account Information */}
            <Typography variant="h6" gutterBottom color="success.main" sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
              <AccountIcon sx={{ mr: 1 }} />
              Account Details
            </Typography>

            <Grid container spacing={3} sx={{ mb: 3 }}>
              <Grid item xs={12} sm={6}>
                <FormControl fullWidth required>
                  <InputLabel>Account Type</InputLabel>
                  <Select
                    name="account_type"
                    value={formData.account_type}
                    onChange={handleInputChange}
                    label="Account Type"
                  >
                    {accountTypes.map((type) => (
                      <MenuItem key={type.value} value={type.value}>
                        {type.label}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Currency"
                  name="currency"
                  value={formData.currency}
                  onChange={handleInputChange}
                  disabled
                  helperText="Currently only GHS is supported"
                />
              </Grid>
              <Grid item xs={12}>
                <TextField
                  fullWidth
                  label="Account Name"
                  name="account_name"
                  value={formData.account_name}
                  onChange={handleInputChange}
                  required
                  helperText="This name will appear on account statements"
                />
              </Grid>
              <Grid item xs={12}>
                <TextField
                  fullWidth
                  label="Initial Deposit (Optional)"
                  name="initial_deposit"
                  type="number"
                  value={formData.initial_deposit}
                  onChange={handleInputChange}
                  inputProps={{ min: 0, step: 0.01 }}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        GHS
                      </InputAdornment>
                    ),
                  }}
                  helperText="Amount to deposit when creating the account"
                />
              </Grid>
            </Grid>

            {formData.initial_deposit && parseFloat(formData.initial_deposit) > 0 && (
              <Typography 
                variant="body2" 
                color="success.main" 
                sx={{ 
                  mb: 3, 
                  fontStyle: 'italic',
                  p: 2,
                  backgroundColor: 'success.light',
                  color: 'success.contrastText',
                  borderRadius: 1,
                  textAlign: 'center'
                }}
              >
                {formatAmountInWords(formData.initial_deposit)}
              </Typography>
            )}

            <Button
              type="submit"
              fullWidth
              variant="contained"
              color="success"
              disabled={processing || !selectedCustomer}
              sx={{ py: 1.5, fontSize: '1.1rem', mt: 2 }}
              startIcon={<AddIcon />}
            >
              {processing ? 'Creating Account...' : 'Create Account'}
            </Button>
          </form>
        </CardContent>
      </Card>
    </Box>
  );
};

export default CreateAccountPage;