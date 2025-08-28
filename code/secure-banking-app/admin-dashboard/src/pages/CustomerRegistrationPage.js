import React, { useState } from 'react';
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
  Divider,
} from '@mui/material';
import {
  PersonAdd as PersonAddIcon,
  Person as PersonIcon,
  Phone as PhoneIcon,
  Email as EmailIcon,
  Home as HomeIcon,
  Badge as BadgeIcon,
  AccountBalance as AccountIcon,
} from '@mui/icons-material';
import axios from 'axios';
import { formatAmountInWords } from '../utils/numberToWords';

const CustomerRegistrationPage = () => {
  const [formData, setFormData] = useState({
    email: '',
    username: '',
    password: '',
    first_name: '',
    last_name: '',
    phone: '',
    date_of_birth: '',
    address: '',
    id_document_type: 'national_id',
    id_document_number: '',
    initial_deposit: '',
    account_type: 'savings',
  });
  const [processing, setProcessing] = useState(false);
  const [alert, setAlert] = useState(null);

  const idDocumentTypes = [
    { value: 'national_id', label: 'National ID Card' },
    { value: 'passport', label: 'Passport' },
    { value: 'drivers_license', label: 'Driver\'s License' },
  ];

  const accountTypes = [
    { value: 'savings', label: 'Savings Account' },
    { value: 'checking', label: 'Checking Account' },
    { value: 'business', label: 'Business Account' },
  ];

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
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setProcessing(true);

    try {
      const response = await axios.post('/api/admin/customers/register', {
        ...formData,
        initial_deposit: parseFloat(formData.initial_deposit) || 0
      });

      showAlert(
        `Customer ${response.data.customer.first_name} ${response.data.customer.last_name} registered successfully! Account Number: ${response.data.primary_account.account_number}`,
        'success'
      );

      // Reset form
      setFormData({
        email: '',
        username: '',
        password: '',
        first_name: '',
        last_name: '',
        phone: '',
        date_of_birth: '',
        address: '',
        id_document_type: 'national_id',
        id_document_number: '',
        initial_deposit: '',
        account_type: 'savings',
      });
    } catch (err) {
      const message = err.response?.data?.message || err.message || 'Registration failed';
      showAlert(message, 'error');
    } finally {
      setProcessing(false);
    }
  };

  const generateRandomPassword = () => {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*';
    let password = '';
    
    // Ensure at least one of each required character type
    password += 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[Math.floor(Math.random() * 26)];
    password += 'abcdefghijklmnopqrstuvwxyz'[Math.floor(Math.random() * 26)];
    password += '0123456789'[Math.floor(Math.random() * 10)];
    password += '!@#$%^&*'[Math.floor(Math.random() * 8)];
    
    // Fill the rest randomly
    for (let i = 4; i < 12; i++) {
      password += chars[Math.floor(Math.random() * chars.length)];
    }
    
    // Shuffle the password
    password = password.split('').sort(() => Math.random() - 0.5).join('');
    
    setFormData(prev => ({
      ...prev,
      password: password
    }));
  };

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 4 }}>
        <Avatar sx={{ bgcolor: 'primary.main', mr: 2 }}>
          <PersonAddIcon />
        </Avatar>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          Register New Customer
        </Typography>
      </Box>

      <Card sx={{ maxWidth: 800, mx: 'auto' }}>
        <CardContent sx={{ p: 4 }}>
          {alert && (
            <Alert severity={alert.severity} sx={{ mb: 3 }}>
              {alert.message}
            </Alert>
          )}

          <form onSubmit={handleSubmit}>
            {/* Personal Information */}
            <Typography variant="h6" gutterBottom color="primary.main" sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
              <PersonIcon sx={{ mr: 1 }} />
              Personal Information
            </Typography>

            <Grid container spacing={3} sx={{ mb: 3 }}>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="First Name"
                  name="first_name"
                  value={formData.first_name}
                  onChange={handleInputChange}
                  required
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Last Name"
                  name="last_name"
                  value={formData.last_name}
                  onChange={handleInputChange}
                  required
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Date of Birth"
                  name="date_of_birth"
                  type="date"
                  value={formData.date_of_birth}
                  onChange={handleInputChange}
                  InputLabelProps={{ shrink: true }}
                  required
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Phone Number"
                  name="phone"
                  value={formData.phone}
                  onChange={handleInputChange}
                  placeholder="0244123456 or +233244123456"
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <PhoneIcon />
                      </InputAdornment>
                    ),
                  }}
                  required
                />
              </Grid>
              <Grid item xs={12}>
                <TextField
                  fullWidth
                  label="Address"
                  name="address"
                  value={formData.address}
                  onChange={handleInputChange}
                  multiline
                  rows={2}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <HomeIcon />
                      </InputAdornment>
                    ),
                  }}
                  required
                />
              </Grid>
            </Grid>

            <Divider sx={{ my: 3 }} />

            {/* Identity Information */}
            <Typography variant="h6" gutterBottom color="secondary.main" sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
              <BadgeIcon sx={{ mr: 1 }} />
              Identity Information
            </Typography>

            <Grid container spacing={3} sx={{ mb: 3 }}>
              <Grid item xs={12} sm={6}>
                <FormControl fullWidth required>
                  <InputLabel>ID Document Type</InputLabel>
                  <Select
                    name="id_document_type"
                    value={formData.id_document_type}
                    onChange={handleInputChange}
                    label="ID Document Type"
                  >
                    {idDocumentTypes.map((type) => (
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
                  label="ID Document Number"
                  name="id_document_number"
                  value={formData.id_document_number}
                  onChange={handleInputChange}
                  required
                />
              </Grid>
            </Grid>

            <Divider sx={{ my: 3 }} />

            {/* Account Information */}
            <Typography variant="h6" gutterBottom color="success.main" sx={{ display: 'flex', alignItems: 'center', mb: 3 }}>
              <AccountIcon sx={{ mr: 1 }} />
              Account Information
            </Typography>

            <Grid container spacing={3} sx={{ mb: 3 }}>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Email Address"
                  name="email"
                  type="email"
                  value={formData.email}
                  onChange={handleInputChange}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <EmailIcon />
                      </InputAdornment>
                    ),
                  }}
                  required
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Username"
                  name="username"
                  value={formData.username}
                  onChange={handleInputChange}
                  required
                />
              </Grid>
              <Grid item xs={12} sm={8}>
                <TextField
                  fullWidth
                  label="Password"
                  name="password"
                  value={formData.password}
                  onChange={handleInputChange}
                  helperText="Must contain uppercase, lowercase, number, and special character"
                  required
                />
              </Grid>
              <Grid item xs={12} sm={4}>
                <Button
                  fullWidth
                  variant="outlined"
                  onClick={generateRandomPassword}
                  sx={{ height: '56px' }}
                >
                  Generate Password
                </Button>
              </Grid>
              <Grid item xs={12} sm={6}>
                <FormControl fullWidth>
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
                />
              </Grid>
            </Grid>

            {formData.initial_deposit && parseFloat(formData.initial_deposit) > 0 && (
              <Typography 
                variant="body2" 
                color="primary" 
                sx={{ 
                  mb: 3, 
                  fontStyle: 'italic',
                  p: 2,
                  backgroundColor: 'primary.light',
                  color: 'primary.contrastText',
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
              color="primary"
              disabled={processing}
              sx={{ py: 1.5, fontSize: '1.1rem', mt: 2 }}
              startIcon={<PersonAddIcon />}
            >
              {processing ? 'Registering Customer...' : 'Register Customer'}
            </Button>
          </form>
        </CardContent>
      </Card>
    </Box>
  );
};

export default CustomerRegistrationPage;