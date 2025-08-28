import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';
import CustomerLogin from './components/CustomerLogin';
import CustomerDashboard from './components/CustomerDashboard';
import CustomerProtectedRoute from './components/CustomerProtectedRoute';
import { CustomerAuthProvider } from './context/CustomerAuthContext';
import { SocketProvider } from './context/SocketContext';

// Configure axios defaults for customer endpoints
import axios from 'axios';
axios.defaults.baseURL = 'http://localhost:8080';

const theme = createTheme({
  palette: {
    primary: {
      main: '#2196f3',
      dark: '#1976d2',
    },
    secondary: {
      main: '#f50057',
    },
    background: {
      default: '#f5f5f5',
    },
  },
  typography: {
    fontFamily: '"Roboto", "Helvetica", "Arial", sans-serif',
  },
  components: {
    MuiAppBar: {
      styleOverrides: {
        root: {
          background: 'linear-gradient(135deg, #2196f3 0%, #1976d2 100%)',
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          borderRadius: 8,
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: 12,
          boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)',
        },
      },
    },
  },
});

function CustomerApp() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <CustomerAuthProvider>
        <SocketProvider>
          <Router>
            <div className="CustomerApp">
              <Routes>
                <Route path="/customer/login" element={<CustomerLogin />} />
                <Route 
                  path="/customer/*" 
                  element={
                    <CustomerProtectedRoute>
                      <CustomerDashboard />
                    </CustomerProtectedRoute>
                  } 
                />
              </Routes>
            </div>
          </Router>
        </SocketProvider>
      </CustomerAuthProvider>
    </ThemeProvider>
  );
}

export default CustomerApp;