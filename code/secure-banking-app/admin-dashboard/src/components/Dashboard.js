import React, { useState } from 'react';
import { Routes, Route } from 'react-router-dom';
import {
  Box,
  Drawer,
  AppBar,
  Toolbar,
  Typography,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  IconButton,
  Avatar,
  Menu,
  MenuItem,
  Divider,
  useTheme,
  useMediaQuery,
} from '@mui/material';
import {
  Dashboard as DashboardIcon,
  People as PeopleIcon,
  AccountBalance as AccountBalanceIcon,
  Add as DepositIcon,
  Remove as WithdrawIcon,
  SwapHoriz as TransferIcon,
  VerifiedUser as KycIcon,
  Menu as MenuIcon,
  Logout as LogoutIcon,
  Settings as SettingsIcon,
  PersonAdd as PersonAddIcon,
  AccountBox as CreateAccountIcon,
} from '@mui/icons-material';
import { useAuth } from '../context/AuthContext';
import { useNavigate, useLocation } from 'react-router-dom';
import RealtimeNotifications from './RealtimeNotifications';

// Import dashboard components
import DashboardOverview from './dashboard/DashboardOverview';
import CustomersManagement from './dashboard/CustomersManagement';
import AccountsManagement from './dashboard/AccountsManagement';
import KycManagement from './dashboard/KycManagement';

// Import new transaction pages
import DepositPage from '../pages/DepositPage';
import WithdrawalPage from '../pages/WithdrawalPage';
import TransferPage from '../pages/TransferPage';
import CustomerTransferPage from '../pages/CustomerTransferPage';

// Import customer management pages
import CustomerRegistrationPage from '../pages/CustomerRegistrationPage';
import CreateAccountPage from '../pages/CreateAccountPage';

const drawerWidth = 280;

const menuItems = [
  { text: 'Dashboard', icon: <DashboardIcon />, path: '/' },
  { text: 'Customers', icon: <PeopleIcon />, path: '/customers', adminOnly: true },
  { text: 'Accounts', icon: <AccountBalanceIcon />, path: '/accounts', adminOnly: true },
  { text: 'Register Customer', icon: <PersonAddIcon />, path: '/register-customer', adminOnly: true },
  { text: 'Create Account', icon: <CreateAccountIcon />, path: '/create-account', adminOnly: true },
  { text: 'Deposit', icon: <DepositIcon />, path: '/deposit', adminOnly: true },
  { text: 'Withdrawal', icon: <WithdrawIcon />, path: '/withdrawal', adminOnly: true },
  { text: 'Transfer (Admin)', icon: <TransferIcon />, path: '/transfer', adminOnly: true },
  { text: 'Send Money', icon: <TransferIcon />, path: '/customer-transfer', customerOnly: true },
  { text: 'KYC Verification', icon: <KycIcon />, path: '/kyc', adminOnly: true },
];

const Dashboard = () => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [anchorEl, setAnchorEl] = useState(null);
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'));
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const handleDrawerToggle = () => {
    setMobileOpen(!mobileOpen);
  };

  const handleMenuClick = (event) => {
    setAnchorEl(event.currentTarget);
  };

  const handleMenuClose = () => {
    setAnchorEl(null);
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
    handleMenuClose();
  };

  const handleNavigation = (path) => {
    navigate(path);
    if (isMobile) {
      setMobileOpen(false);
    }
  };

  const drawer = (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <Box sx={{ p: 3, textAlign: 'center' }}>
        <Avatar
          sx={{
            width: 64,
            height: 64,
            mx: 'auto',
            mb: 2,
            background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            fontSize: '2rem',
          }}
        >
          {user?.first_name?.charAt(0) || 'A'}
        </Avatar>
        <Typography variant="h6" sx={{ fontWeight: 600 }}>
          {user?.first_name} {user?.last_name}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          System Administrator
        </Typography>
      </Box>
      
      <Divider />
      
      <List sx={{ flex: 1, px: 2, py: 1 }}>
        {menuItems.filter(item => {
          if (item.adminOnly && user?.role !== 'admin') return false;
          if (item.customerOnly && user?.role === 'admin') return false;
          return true;
        }).map((item) => (
          <ListItem key={item.text} disablePadding sx={{ mb: 1 }}>
            <ListItemButton
              onClick={() => handleNavigation(item.path)}
              selected={location.pathname === item.path}
              sx={{
                borderRadius: 2,
                '&.Mui-selected': {
                  background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
                  color: 'white',
                  '&:hover': {
                    background: 'linear-gradient(135deg, #5a6fd8 0%, #6a4190 100%)',
                  },
                  '& .MuiListItemIcon-root': {
                    color: 'white',
                  },
                },
                '&:hover': {
                  backgroundColor: 'rgba(102, 126, 234, 0.1)',
                },
              }}
            >
              <ListItemIcon sx={{ minWidth: 40 }}>{item.icon}</ListItemIcon>
              <ListItemText primary={item.text} />
            </ListItemButton>
          </ListItem>
        ))}
      </List>

      <Divider />
      
      <Box sx={{ p: 2 }}>
        <ListItemButton
          onClick={handleLogout}
          sx={{
            borderRadius: 2,
            color: 'error.main',
            '&:hover': {
              backgroundColor: 'rgba(244, 67, 54, 0.1)',
            },
          }}
        >
          <ListItemIcon sx={{ minWidth: 40 }}>
            <LogoutIcon color="error" />
          </ListItemIcon>
          <ListItemText primary="Logout" />
        </ListItemButton>
      </Box>
    </Box>
  );

  return (
    <Box sx={{ display: 'flex' }}>
      <AppBar
        position="fixed"
        sx={{
          width: { md: `calc(100% - ${drawerWidth}px)` },
          ml: { md: `${drawerWidth}px` },
        }}
      >
        <Toolbar>
          <IconButton
            color="inherit"
            aria-label="open drawer"
            edge="start"
            onClick={handleDrawerToggle}
            sx={{ mr: 2, display: { md: 'none' } }}
          >
            <MenuIcon />
          </IconButton>
          
          <Typography variant="h6" noWrap component="div" sx={{ flexGrow: 1 }}>
            Admin Dashboard
          </Typography>
          
          <RealtimeNotifications />
          
          <IconButton color="inherit" onClick={handleMenuClick}>
            <Avatar
              sx={{
                width: 32,
                height: 32,
                background: 'rgba(255, 255, 255, 0.2)',
                fontSize: '1rem',
              }}
            >
              {user?.first_name?.charAt(0) || 'A'}
            </Avatar>
          </IconButton>
          
          <Menu
            anchorEl={anchorEl}
            open={Boolean(anchorEl)}
            onClose={handleMenuClose}
            onClick={handleMenuClose}
          >
            <MenuItem>
              <ListItemIcon>
                <SettingsIcon fontSize="small" />
              </ListItemIcon>
              Settings
            </MenuItem>
            <MenuItem onClick={handleLogout}>
              <ListItemIcon>
                <LogoutIcon fontSize="small" />
              </ListItemIcon>
              Logout
            </MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>

      <Box
        component="nav"
        sx={{ width: { md: drawerWidth }, flexShrink: { md: 0 } }}
      >
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={handleDrawerToggle}
          ModalProps={{ keepMounted: true }}
          sx={{
            display: { xs: 'block', md: 'none' },
            '& .MuiDrawer-paper': {
              boxSizing: 'border-box',
              width: drawerWidth,
            },
          }}
        >
          {drawer}
        </Drawer>
        
        <Drawer
          variant="permanent"
          sx={{
            display: { xs: 'none', md: 'block' },
            '& .MuiDrawer-paper': {
              boxSizing: 'border-box',
              width: drawerWidth,
            },
          }}
          open
        >
          {drawer}
        </Drawer>
      </Box>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          p: 3,
          width: { md: `calc(100% - ${drawerWidth}px)` },
        }}
      >
        <Toolbar />
        <Routes>
          <Route path="/" element={<DashboardOverview />} />
          <Route path="/customers" element={<CustomersManagement />} />
          <Route path="/accounts" element={<AccountsManagement />} />
          <Route path="/register-customer" element={<CustomerRegistrationPage />} />
          <Route path="/create-account" element={<CreateAccountPage />} />
          <Route path="/deposit" element={<DepositPage />} />
          <Route path="/withdrawal" element={<WithdrawalPage />} />
          <Route path="/transfer" element={<TransferPage />} />
          <Route path="/customer-transfer" element={<CustomerTransferPage />} />
          <Route path="/kyc" element={<KycManagement />} />
        </Routes>
      </Box>
    </Box>
  );
};

export default Dashboard;