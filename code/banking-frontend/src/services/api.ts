import axios from 'axios';
import toast from 'react-hot-toast';

// API Base URL - matches your Flask backend
const API_BASE_URL = 'http://127.0.0.1:8080/api';

// Create axios instance with default config
const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 10000,
});

// Request interceptor to add auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    console.log('🔍 API Request interceptor:', {
      url: config.url,
      hasToken: !!token,
      tokenLength: token?.length || 0,
      headers: config.headers.Authorization ? 'Has Auth Header' : 'No Auth Header'
    });
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor to handle common errors
api.interceptors.response.use(
  (response) => {
    return response;
  },
  (error) => {
    if (error.response?.status === 401) {
      // Only redirect if we're not on auth pages and not during login/register
      const isAuthPage = window.location.pathname === '/login' || window.location.pathname === '/register';
      const isAuthRequest = error.config?.url?.includes('/auth/login') || error.config?.url?.includes('/auth/register');
      
      if (!isAuthPage && !isAuthRequest) {
        // Token expired or unauthorized - only clear tokens and redirect for non-auth requests
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.location.href = '/login';
      }
    } else if (error.response?.status >= 500) {
      toast.error('Server error. Please try again later.');
    } else if (error.code === 'ECONNABORTED') {
      toast.error('Request timeout. Please check your connection.');
    }
    return Promise.reject(error);
  }
);

// Types
export interface User {
  id: number;
  email: string;
  username: string;
  first_name: string;
  last_name: string;
  phone: string;
  is_active: boolean;
  is_verified: boolean;
  kyc_status: string;
  created_at: string;
  last_login?: string;
}

export interface Account {
  id: number;
  account_number: string;
  account_type: string;
  account_name: string;
  balance: number;
  available_balance: number;
  currency: string;
  status: string;
  is_frozen: boolean;
  created_at: string;
  last_transaction_date?: string;
}

export interface Transaction {
  id: number;
  reference_number: string;
  transaction_type: string;
  amount: number;
  fee: number;
  currency: string;
  status: string;
  description: string;
  from_account_id?: number;
  to_account_id?: number;
  created_at: string;
  completed_at?: string;
}

export interface MobileMoneyProvider {
  name: string;
  available: boolean;
  transaction_types: string[];
  limits: {
    min_amount: number;
    max_amount: number;
    daily_limit: number;
  };
  fees: Record<string, number>;
}

export interface BankInfo {
  name: string;
  swift_code: string;
  bank_code: string;
  country: string;
  address: string;
  supported_types: string[];
}

export interface TransferType {
  name: string;
  description: string;
  processing_time: string;
  fee_structure: string;
  min_amount: number;
  max_amount: number;
  requires_approval: boolean;
  supported_currencies: string[];
}

// Auth API
export const authAPI = {
  register: async (userData: {
    email: string;
    username: string;
    password: string;
    first_name: string;
    last_name: string;
    phone: string;
    date_of_birth: string;
  }) => {
    const response = await api.post('/auth/register', userData);
    return response.data;
  },

  login: async (credentials: { identifier: string; password: string }) => {
    const response = await api.post('/auth/login', credentials);
    return response.data;
  },

  logout: async () => {
    const response = await api.post('/auth/logout');
    return response.data;
  },

  refreshToken: async () => {
    const refreshToken = localStorage.getItem('refresh_token');
    if (!refreshToken) throw new Error('No refresh token');
    
    const response = await api.post('/auth/refresh', {}, {
      headers: { Authorization: `Bearer ${refreshToken}` }
    });
    return response.data;
  },

  getProfile: async (): Promise<{ user: User }> => {
    const response = await api.get('/auth/profile');
    return response.data;
  },

  changePassword: async (passwordData: {
    current_password: string;
    new_password: string;
  }) => {
    const response = await api.post('/auth/change-password', passwordData);
    return response.data;
  },

  submitKYC: async () => {
    const response = await api.post('/auth/verify-kyc');
    return response.data;
  },

  getSecurityActivity: async () => {
    const response = await api.get('/auth/security/activity');
    return response.data;
  },
};

// Accounts API
export const accountsAPI = {
  getAccounts: async (): Promise<{ accounts: Account[] }> => {
    const response = await api.get('/accounts/');
    return response.data;
  },

  getAccount: async (accountId: number): Promise<{ account: Account }> => {
    const response = await api.get(`/accounts/${accountId}`);
    return response.data;
  },

  createAccount: async (accountData: {
    account_type: string;
    account_name: string;
    currency?: string;
    initial_deposit?: number;
  }): Promise<{ account: Account }> => {
    const response = await api.post('/accounts/', accountData);
    return response.data;
  },

  getBalance: async (accountId: number) => {
    const response = await api.get(`/accounts/${accountId}/balance`);
    return response.data;
  },

  getStatement: async (accountId: number, params?: {
    limit?: number;
    page?: number;
  }) => {
    const response = await api.get(`/accounts/${accountId}/statement`, { params });
    return response.data;
  },

  freezeAccount: async (accountId: number, reason: string) => {
    const response = await api.post(`/accounts/${accountId}/freeze`, { reason });
    return response.data;
  },

  unfreezeAccount: async (accountId: number) => {
    const response = await api.post(`/accounts/${accountId}/unfreeze`);
    return response.data;
  },
};

// Transactions API
export const transactionsAPI = {
  getTransactions: async (params?: {
    limit?: number;
    page?: number;
    status?: string;
    type?: string;
  }): Promise<{ transactions: Transaction[] }> => {
    const response = await api.get('/transactions/', { params });
    return response.data;
  },

  getTransaction: async (transactionId: number): Promise<{ transaction: Transaction }> => {
    const response = await api.get(`/transactions/${transactionId}`);
    return response.data;
  },

  transfer: async (transferData: {
    from_account_id: number;
    to_account_number: string;
    amount: number;
    description: string;
    notes?: string;
  }): Promise<{ transaction: Transaction }> => {
    const response = await api.post('/transactions/transfer', transferData);
    return response.data;
  },

  deposit: async (depositData: {
    account_id: number;
    amount: number;
    description: string;
    notes?: string;
  }): Promise<{ transaction: Transaction }> => {
    const response = await api.post('/transactions/deposit', depositData);
    return response.data;
  },

  withdraw: async (withdrawalData: {
    account_id: number;
    amount: number;
    description: string;
    notes?: string;
  }): Promise<{ transaction: Transaction }> => {
    const response = await api.post('/transactions/withdrawal', withdrawalData);
    return response.data;
  },

  cancelTransaction: async (transactionId: number, reason?: string) => {
    const response = await api.post(`/transactions/${transactionId}/cancel`, { reason });
    return response.data;
  },

  getTransactionHistory: async (params?: {
    limit?: number;
    page?: number;
    from_date?: string;
    to_date?: string;
    min_amount?: number;
    max_amount?: number;
  }) => {
    const response = await api.get('/transactions/history', { params });
    return response.data;
  },

  lookupAccount: async (lookupData: {
    search_value: string;
    search_type: 'account_number' | 'phone';
  }) => {
    const response = await api.post('/transactions/lookup-account', lookupData);
    return response.data;
  },
};

// Mobile Money API
export const mobileMoneyAPI = {
  getProviders: async (): Promise<{ providers: Record<string, MobileMoneyProvider> }> => {
    const response = await api.get('/mobile-money/providers');
    return response.data;
  },

  getTransactions: async (params?: {
    limit?: number;
    page?: number;
    provider?: string;
    status?: string;
  }) => {
    const response = await api.get('/mobile-money/transactions', { params });
    return response.data;
  },

  payIn: async (payInData: {
    provider: string;
    amount: number;
    mobile_number: string;
    account_id: number;
    description: string;
    notes?: string;
  }) => {
    const response = await api.post('/mobile-money/pay-in', payInData);
    return response.data;
  },

  payOut: async (payOutData: {
    provider: string;
    amount: number;
    mobile_number: string;
    account_id: number;
    description: string;
    notes?: string;
  }) => {
    const response = await api.post('/mobile-money/pay-out', payOutData);
    return response.data;
  },

  validateNumber: async (data: { mobile_number: string; provider: string }) => {
    const response = await api.post('/mobile-money/validate-number', data);
    return response.data;
  },
};

// Interbank API
export const interbankAPI = {
  searchBanks: async (params: {
    query: string;
    country?: string;
    transfer_type?: string;
  }): Promise<{ banks: BankInfo[] }> => {
    const response = await api.get('/interbank/banks/search', { params });
    return response.data;
  },

  getTransferTypes: async (): Promise<{ transfer_types: Record<string, TransferType> }> => {
    const response = await api.get('/interbank/transfer-types');
    return response.data;
  },

  calculateFees: async (feeData: {
    transfer_type: string;
    amount: number;
  }) => {
    const response = await api.post('/interbank/fees/calculate', feeData);
    return response.data;
  },

  initiateTransfer: async (transferData: {
    transfer_type: string;
    amount: number;
    from_account_id: number;
    beneficiary_bank_name: string;
    beneficiary_bank_code: string;
    beneficiary_name: string;
    beneficiary_account_number: string;
    purpose_of_payment: string;
    beneficiary_address?: string;
    payment_details?: string;
  }) => {
    const response = await api.post('/interbank/transfer', transferData);
    return response.data;
  },

  getTransactions: async (params?: {
    limit?: number;
    page?: number;
    transfer_type?: string;
    status?: string;
  }) => {
    const response = await api.get('/interbank/transactions', { params });
    return response.data;
  },

  validateBeneficiary: async (data: {
    beneficiary_bank_code: string;
    beneficiary_account_number: string;
    transfer_type: string;
  }) => {
    const response = await api.post('/interbank/validate-beneficiary', data);
    return response.data;
  },

  trackTransfer: async (transactionId: number) => {
    const response = await api.get(`/interbank/status/${transactionId}/track`);
    return response.data;
  },
};

// Utility functions
export const setAuthToken = (token: string) => {
  localStorage.setItem('access_token', token);
};

export const removeAuthToken = () => {
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
};

export const getAuthToken = () => {
  return localStorage.getItem('access_token');
};

export default api;