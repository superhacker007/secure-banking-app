import React, { createContext, useContext, useState, useEffect } from 'react';
import type { ReactNode } from 'react';
import { authAPI, setAuthToken, removeAuthToken, getAuthToken } from '../services/api';
import type { User } from '../services/api';
import toast from 'react-hot-toast';

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (identifier: string, password: string) => Promise<void>;
  register: (userData: RegisterData) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

interface RegisterData {
  email: string;
  username: string;
  password: string;
  first_name: string;
  last_name: string;
  phone: string;
  date_of_birth: string;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

interface AuthProviderProps {
  children: ReactNode;
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Calculate authentication status based on user state and token presence
  const isAuthenticated = !!user;

  useEffect(() => {
    initializeAuth();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const initializeAuth = async () => {
    const token = getAuthToken();
    
    if (token) {
      try {
        await refreshUser();
      } catch (error) {
        console.error('Failed to initialize auth:', error);
        removeAuthToken();
        setUser(null);
      }
    }
    setIsLoading(false);
  };

  const refreshUser = async () => {
    const response = await authAPI.getProfile();
    setUser(response.user);
  };

  const login = async (identifier: string, password: string) => {
    console.log('🔐 Starting login process...');
    try {
      const response = await authAPI.login({ identifier, password });
      console.log('✅ Login API response:', response);
      
      // Store tokens first
      console.log('💾 Storing tokens...');
      setAuthToken(response.access_token);
      localStorage.setItem('refresh_token', response.refresh_token);
      console.log('💾 Tokens stored. Access token length:', response.access_token?.length);
      
      // Verify tokens are in localStorage
      console.log('🔍 Verifying localStorage:', {
        access_token: !!localStorage.getItem('access_token'),
        refresh_token: !!localStorage.getItem('refresh_token')
      });
      
      // Set user data immediately
      setUser(response.user);
      console.log('👤 User set:', response.user);
      
      toast.success(`Welcome back, ${response.user.first_name}!`);
    } catch (error) {
      console.error('❌ Login failed:', error);
      const errorMessage = (error as any).response?.data?.message || 'Login failed';
      toast.error(errorMessage);
      throw new Error(errorMessage);
    }
  };

  const register = async (userData: RegisterData) => {
    console.log('📝 Starting registration process...');
    try {
      const response = await authAPI.register(userData);
      console.log('✅ Registration API response:', response);
      
      // Store tokens first
      console.log('💾 Storing tokens...');
      setAuthToken(response.access_token);
      localStorage.setItem('refresh_token', response.refresh_token);
      console.log('💾 Tokens stored. Access token length:', response.access_token?.length);
      
      // Verify tokens are in localStorage
      console.log('🔍 Verifying localStorage:', {
        access_token: !!localStorage.getItem('access_token'),
        refresh_token: !!localStorage.getItem('refresh_token')
      });
      
      // Set user data immediately
      setUser(response.user);
      console.log('👤 User set:', response.user);
      
      toast.success(`Welcome to Secure Bank, ${response.user.first_name}!`);
    } catch (error) {
      console.error('❌ Registration failed:', error);
      const errorMessage = (error as any).response?.data?.message || 'Registration failed';
      toast.error(errorMessage);
      throw new Error(errorMessage);
    }
  };

  const logout = async () => {
    try {
      await authAPI.logout();
    } catch (error) {
      // Continue with logout even if API call fails
      console.error('Logout API call failed:', error);
    } finally {
      removeAuthToken();
      setUser(null);
      toast.success('Logged out successfully');
    }
  };

  const value: AuthContextType = {
    user,
    isAuthenticated,
    isLoading,
    login,
    register,
    logout,
    refreshUser,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};