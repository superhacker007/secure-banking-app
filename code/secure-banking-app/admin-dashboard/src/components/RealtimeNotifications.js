import React, { useState } from 'react';
import {
  Badge,
  IconButton,
  Menu,
  MenuItem,
  Typography,
  Box,
  Chip,
  Divider,
  Button,
  Alert,
} from '@mui/material';
import {
  Notifications as NotificationIcon,
  AccountBalance,
  SwapHoriz,
  CheckCircle,
  Error,
  Clear
} from '@mui/icons-material';
import { useSocket } from '../context/SocketContext';

const RealtimeNotifications = () => {
  const { 
    connected, 
    transactionNotifications, 
    clearNotification, 
    clearAllNotifications 
  } = useSocket();
  
  const [anchorEl, setAnchorEl] = useState(null);
  const open = Boolean(anchorEl);

  const handleClick = (event) => {
    setAnchorEl(event.currentTarget);
  };

  const handleClose = () => {
    setAnchorEl(null);
  };

  const getNotificationIcon = (type) => {
    switch (type) {
      case 'transaction_completed':
        return <SwapHoriz color="success" />;
      case 'admin_transaction_update':
        return <CheckCircle color="primary" />;
      case 'account_status_changed':
        return <AccountBalance color="warning" />;
      default:
        return <NotificationIcon />;
    }
  };

  const getNotificationMessage = (notification) => {
    const { type, data } = notification;
    
    switch (type) {
      case 'transaction_completed':
        return `Transaction ${data.reference_number} completed - ${data.currency} ${data.amount}`;
      case 'admin_transaction_update':
        return `New ${data.transaction.transaction_type} transaction - ${data.transaction.currency} ${data.transaction.amount}`;
      case 'account_status_changed':
        return `Account ${data.account_number} status changed to ${data.status}`;
      default:
        return 'New notification';
    }
  };

  const formatTime = (timestamp) => {
    return new Date(timestamp).toLocaleTimeString();
  };

  return (
    <>
      <IconButton
        color="inherit"
        onClick={handleClick}
        sx={{ ml: 2 }}
      >
        <Badge 
          badgeContent={transactionNotifications.length} 
          color="error"
          max={99}
        >
          <NotificationIcon />
        </Badge>
      </IconButton>

      <Menu
        anchorEl={anchorEl}
        open={open}
        onClose={handleClose}
        PaperProps={{
          sx: {
            width: 400,
            maxHeight: 500,
            overflow: 'auto'
          }
        }}
        transformOrigin={{ horizontal: 'right', vertical: 'top' }}
        anchorOrigin={{ horizontal: 'right', vertical: 'bottom' }}
      >
        <Box sx={{ p: 2, pb: 1 }}>
          <Typography variant="h6" sx={{ mb: 1 }}>
            Real-time Updates
          </Typography>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
            <Chip
              size="small"
              label={connected ? 'Connected' : 'Disconnected'}
              color={connected ? 'success' : 'error'}
              variant="outlined"
            />
            {transactionNotifications.length > 0 && (
              <Button
                size="small"
                onClick={clearAllNotifications}
                startIcon={<Clear />}
              >
                Clear All
              </Button>
            )}
          </Box>
        </Box>
        
        <Divider />

        {!connected && (
          <Box sx={{ p: 2 }}>
            <Alert severity="warning" size="small">
              Not connected to real-time server. Some updates may be delayed.
            </Alert>
          </Box>
        )}

        {transactionNotifications.length === 0 ? (
          <Box sx={{ p: 2, textAlign: 'center' }}>
            <Typography variant="body2" color="text.secondary">
              No new notifications
            </Typography>
          </Box>
        ) : (
          transactionNotifications.map((notification) => (
            <MenuItem
              key={notification.id}
              onClick={() => clearNotification(notification.id)}
              sx={{ 
                flexDirection: 'column', 
                alignItems: 'stretch',
                py: 1.5,
                borderBottom: '1px solid rgba(0,0,0,0.1)'
              }}
            >
              <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1 }}>
                {getNotificationIcon(notification.type)}
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography 
                    variant="body2" 
                    sx={{ 
                      fontWeight: 500,
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      whiteSpace: 'normal',
                      lineHeight: 1.3
                    }}
                  >
                    {getNotificationMessage(notification)}
                  </Typography>
                  <Typography 
                    variant="caption" 
                    color="text.secondary"
                    sx={{ display: 'block', mt: 0.5 }}
                  >
                    {formatTime(notification.timestamp)}
                  </Typography>
                </Box>
                <IconButton
                  size="small"
                  onClick={(e) => {
                    e.stopPropagation();
                    clearNotification(notification.id);
                  }}
                  sx={{ opacity: 0.6, '&:hover': { opacity: 1 } }}
                >
                  <Clear fontSize="small" />
                </IconButton>
              </Box>
            </MenuItem>
          ))
        )}
      </Menu>
    </>
  );
};

export default RealtimeNotifications;