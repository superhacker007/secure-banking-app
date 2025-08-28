import React, { useState, useEffect } from 'react';
import { useSocket } from '../../context/SocketContext';
import {
  Grid,
  Card,
  CardContent,
  Typography,
  Box,
  Alert,
  CircularProgress,
  Avatar,
} from '@mui/material';
import {
  People as PeopleIcon,
  AccountBalance as AccountIcon,
  PendingActions as PendingIcon,
  AttachMoney as MoneyIcon,
  TrendingUp as TrendingUpIcon,
} from '@mui/icons-material';
import axios from 'axios';

const StatCard = ({ title, value, icon, color, subtitle }) => (
  <Card sx={{ height: '100%' }}>
    <CardContent>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Box>
          <Typography color="text.secondary" gutterBottom variant="h6">
            {title}
          </Typography>
          <Typography variant="h4" component="div" sx={{ fontWeight: 'bold', color }}>
            {value}
          </Typography>
          {subtitle && (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              {subtitle}
            </Typography>
          )}
        </Box>
        <Avatar
          sx={{
            backgroundColor: color,
            width: 56,
            height: 56,
          }}
        >
          {icon}
        </Avatar>
      </Box>
    </CardContent>
  </Card>
);

const DashboardOverview = () => {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const { transactionNotifications, balanceUpdates } = useSocket();

  useEffect(() => {
    fetchDashboardStats();
  }, []);

  // Refresh dashboard stats when transactions occur or balances update
  useEffect(() => {
    if (transactionNotifications.length > 0 || Object.keys(balanceUpdates).length > 0) {
      fetchDashboardStats();
    }
  }, [transactionNotifications, balanceUpdates]);

  const fetchDashboardStats = async () => {
    try {
      setLoading(true);
      const response = await axios.get('/api/admin/dashboard');
      setStats(response.data);
      setError('');
    } catch (err) {
      console.error('Error fetching dashboard stats:', err);
      setError('Failed to load dashboard statistics');
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-GH', {
      style: 'currency',
      currency: 'GHS',
    }).format(amount || 0);
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: 400 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (error) {
    return (
      <Alert severity="error" sx={{ mb: 3 }}>
        {error}
      </Alert>
    );
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom sx={{ fontWeight: 600, mb: 4 }}>
        Dashboard Overview
      </Typography>

      <Grid container spacing={3}>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Total Users"
            value={stats?.total_users || 0}
            icon={<PeopleIcon />}
            color="#1976d2"
            subtitle={`${stats?.active_users || 0} active users`}
          />
        </Grid>
        
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Total Accounts"
            value={stats?.total_accounts || 0}
            icon={<AccountIcon />}
            color="#2e7d32"
            subtitle="Bank accounts opened"
          />
        </Grid>
        
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Pending KYC"
            value={stats?.pending_kyc || 0}
            icon={<PendingIcon />}
            color="#ed6c02"
            subtitle="Awaiting verification"
          />
        </Grid>
        
        <Grid item xs={12} sm={6} md={3}>
          <StatCard
            title="Total Balance"
            value={formatCurrency(stats?.total_balance)}
            icon={<MoneyIcon />}
            color="#9c27b0"
            subtitle="Across all accounts"
          />
        </Grid>

        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                System Health
              </Typography>
              <Box sx={{ mt: 2 }}>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Active Users: {stats?.active_users || 0}
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Verified Users: {stats?.verified_users || 0}
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Total Transactions: {stats?.total_transactions || 0}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Security Alerts: {stats?.security_alerts || 0}
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Quick Actions
              </Typography>
              <Box sx={{ mt: 2 }}>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  • Process pending KYC verifications
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  • Review account activities
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  • Process deposits and withdrawals
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  • Monitor system security alerts
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
};

export default DashboardOverview;