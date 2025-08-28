import React, { createContext, useContext, useEffect, useState } from 'react';
import { io } from 'socket.io-client';
import { useAuth } from './AuthContext';

const SocketContext = createContext();

export const useSocket = () => {
  const context = useContext(SocketContext);
  if (!context) {
    throw new Error('useSocket must be used within a SocketProvider');
  }
  return context;
};

export const SocketProvider = ({ children }) => {
  const [socket, setSocket] = useState(null);
  const [connected, setConnected] = useState(false);
  const [balanceUpdates, setBalanceUpdates] = useState({});
  const [transactionNotifications, setTransactionNotifications] = useState([]);
  const { user } = useAuth();

  useEffect(() => {
    if (user) {
      // Initialize socket connection
      const newSocket = io('http://localhost:8080', {
        auth: {
          user_id: user.id,
          role: user.role
        },
        autoConnect: true
      });

      // Connection event handlers
      newSocket.on('connect', () => {
        console.log('Connected to real-time server');
        setConnected(true);
        
        // Join appropriate rooms
        if (user.role === 'admin') {
          newSocket.emit('join_admin_room', { role: user.role });
        } else {
          newSocket.emit('join_user_room', { user_id: user.id });
        }
      });

      newSocket.on('disconnect', () => {
        console.log('Disconnected from real-time server');
        setConnected(false);
      });

      newSocket.on('error', (error) => {
        console.error('Socket error:', error);
      });

      // Balance update handlers
      newSocket.on('balance_updated', (data) => {
        console.log('Balance updated:', data);
        setBalanceUpdates(prev => ({
          ...prev,
          [data.account_id]: data
        }));
      });

      newSocket.on('admin_balance_update', (data) => {
        console.log('Admin balance update:', data);
        if (user.role === 'admin') {
          setBalanceUpdates(prev => ({
            ...prev,
            [data.account_data.account_id]: data.account_data
          }));
        }
      });

      // Transaction notification handlers
      newSocket.on('transaction_completed', (transaction) => {
        console.log('Transaction completed:', transaction);
        setTransactionNotifications(prev => [
          {
            id: Date.now(),
            type: 'transaction_completed',
            data: transaction,
            timestamp: new Date()
          },
          ...prev.slice(0, 49) // Keep last 50 notifications
        ]);
      });

      newSocket.on('admin_transaction_update', (data) => {
        console.log('Admin transaction update:', data);
        if (user.role === 'admin') {
          setTransactionNotifications(prev => [
            {
              id: Date.now(),
              type: 'admin_transaction_update',
              data: data,
              timestamp: new Date()
            },
            ...prev.slice(0, 49)
          ]);
        }
      });

      // Account status handlers
      newSocket.on('account_status_changed', (data) => {
        console.log('Account status changed:', data);
        setTransactionNotifications(prev => [
          {
            id: Date.now(),
            type: 'account_status_changed',
            data: data,
            timestamp: new Date()
          },
          ...prev.slice(0, 49)
        ]);
      });

      setSocket(newSocket);

      // Cleanup on unmount
      return () => {
        newSocket.disconnect();
        setSocket(null);
        setConnected(false);
      };
    }
  }, [user]);

  const clearBalanceUpdate = (accountId) => {
    setBalanceUpdates(prev => {
      const updated = { ...prev };
      delete updated[accountId];
      return updated;
    });
  };

  const clearNotification = (notificationId) => {
    setTransactionNotifications(prev => 
      prev.filter(notification => notification.id !== notificationId)
    );
  };

  const clearAllNotifications = () => {
    setTransactionNotifications([]);
  };

  const value = {
    socket,
    connected,
    balanceUpdates,
    transactionNotifications,
    clearBalanceUpdate,
    clearNotification,
    clearAllNotifications
  };

  return (
    <SocketContext.Provider value={value}>
      {children}
    </SocketContext.Provider>
  );
};