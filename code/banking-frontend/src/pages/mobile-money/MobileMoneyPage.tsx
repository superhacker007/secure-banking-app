import React, { useState, useEffect } from 'react';
import { mobileMoneyAPI, accountsAPI } from '../../services/api';
import type { Account, MobileMoneyProvider } from '../../services/api';
import LoadingSpinner from '../../components/UI/LoadingSpinner';
import toast from 'react-hot-toast';

const MobileMoneyPage: React.FC = () => {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [providers, setProviders] = useState<Record<string, MobileMoneyProvider>>({});
  const [transactions, setTransactions] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'payin' | 'payout' | 'history'>('payin');
  
  // Pay In form state
  const [payInForm, setPayInForm] = useState({
    provider: 'mtn',
    amount: '',
    mobile_number: '',
    account_id: '',
    description: '',
    notes: ''
  });
  const [isPayingIn, setIsPayingIn] = useState(false);

  // Pay Out form state
  const [payOutForm, setPayOutForm] = useState({
    provider: 'mtn',
    amount: '',
    mobile_number: '',
    account_id: '',
    description: '',
    notes: ''
  });
  const [isPayingOut, setIsPayingOut] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [accountsResponse, providersResponse, transactionsResponse] = await Promise.all([
        accountsAPI.getAccounts(),
        mobileMoneyAPI.getProviders(),
        mobileMoneyAPI.getTransactions({ limit: 10 })
      ]);

      setAccounts(accountsResponse.accounts);
      setProviders(providersResponse.providers);
      setTransactions(transactionsResponse.transactions || []);
    } catch (error) {
      toast.error('Failed to load mobile money data');
    } finally {
      setIsLoading(false);
    }
  };

  const handlePayIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsPayingIn(true);

    try {
      await mobileMoneyAPI.payIn({
        provider: payInForm.provider,
        amount: parseFloat(payInForm.amount),
        mobile_number: payInForm.mobile_number,
        account_id: parseInt(payInForm.account_id),
        description: payInForm.description,
        notes: payInForm.notes
      });

      setPayInForm({
        provider: 'mtn',
        amount: '',
        mobile_number: '',
        account_id: '',
        description: '',
        notes: ''
      });
      toast.success('Pay-in request initiated successfully!');
      fetchData(); // Refresh data
    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Pay-in failed');
    } finally {
      setIsPayingIn(false);
    }
  };

  const handlePayOut = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsPayingOut(true);

    try {
      await mobileMoneyAPI.payOut({
        provider: payOutForm.provider,
        amount: parseFloat(payOutForm.amount),
        mobile_number: payOutForm.mobile_number,
        account_id: parseInt(payOutForm.account_id),
        description: payOutForm.description,
        notes: payOutForm.notes
      });

      setPayOutForm({
        provider: 'mtn',
        amount: '',
        mobile_number: '',
        account_id: '',
        description: '',
        notes: ''
      });
      toast.success('Pay-out request initiated successfully!');
      fetchData(); // Refresh data
    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Pay-out failed');
    } finally {
      setIsPayingOut(false);
    }
  };

  const formatCurrency = (amount: number, currency: string = 'GHS') => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
    }).format(amount);
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getProviderLogo = (provider: string) => {
    const logos = {
      mtn: (
        <div className="w-8 h-8 bg-yellow-500 rounded-full flex items-center justify-center">
          <span className="text-xs font-bold text-white">MTN</span>
        </div>
      ),
      airtel: (
        <div className="w-8 h-8 bg-red-500 rounded-full flex items-center justify-center">
          <span className="text-xs font-bold text-white">ATL</span>
        </div>
      ),
      vodafone: (
        <div className="w-8 h-8 bg-red-600 rounded-full flex items-center justify-center">
          <span className="text-xs font-bold text-white">VOD</span>
        </div>
      )
    };
    return logos[provider as keyof typeof logos] || (
      <div className="w-8 h-8 bg-gray-500 rounded-full flex items-center justify-center">
        <span className="text-xs font-bold text-white">?</span>
      </div>
    );
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-96">
        <LoadingSpinner size="large" text="Loading mobile money services..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Mobile Money</h1>
        <p className="text-gray-600 mt-1">Send and receive money through mobile money services</p>
      </div>

      {/* Provider Overview */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {Object.entries(providers).map(([key, provider]) => (
          <div key={key} className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
            <div className="flex items-center space-x-3">
              {getProviderLogo(key)}
              <div>
                <h3 className="text-sm font-medium text-gray-900 capitalize">{provider.name}</h3>
                <p className={`text-xs ${provider.available ? 'text-green-600' : 'text-red-600'}`}>
                  {provider.available ? 'Available' : 'Unavailable'}
                </p>
              </div>
            </div>
            <div className="mt-3 text-xs text-gray-500">
              <p>Limits: {formatCurrency(provider.limits.min_amount)} - {formatCurrency(provider.limits.max_amount)}</p>
              <p>Daily: {formatCurrency(provider.limits.daily_limit)}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Tab Navigation */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="border-b border-gray-200">
          <nav className="-mb-px flex space-x-8 px-6">
            {[
              { id: 'payin', name: 'Pay In', icon: '📱→💳' },
              { id: 'payout', name: 'Pay Out', icon: '💳→📱' },
              { id: 'history', name: 'History', icon: '📋' }
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                className={`${
                  activeTab === tab.id
                    ? 'border-primary-500 text-primary-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                } whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm flex items-center space-x-2`}
              >
                <span>{tab.icon}</span>
                <span>{tab.name}</span>
              </button>
            ))}
          </nav>
        </div>

        {/* Tab Content */}
        <div className="p-6">
          {/* Pay In Tab */}
          {activeTab === 'payin' && (
            <div>
              <div className="mb-4">
                <h3 className="text-lg font-medium text-gray-900">Pay In from Mobile Money</h3>
                <p className="text-sm text-gray-600">Transfer money from your mobile money wallet to your bank account</p>
              </div>
              
              <form onSubmit={handlePayIn} className="space-y-4 max-w-lg">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Mobile Money Provider *
                  </label>
                  <select
                    required
                    value={payInForm.provider}
                    onChange={(e) => setPayInForm({...payInForm, provider: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  >
                    {Object.entries(providers).map(([key, provider]) => (
                      <option key={key} value={key} disabled={!provider.available}>
                        {provider.name} {!provider.available && '(Unavailable)'}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Mobile Number *
                  </label>
                  <input
                    type="tel"
                    required
                    value={payInForm.mobile_number}
                    onChange={(e) => setPayInForm({...payInForm, mobile_number: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="e.g., 0541234567"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    To Bank Account *
                  </label>
                  <select
                    required
                    value={payInForm.account_id}
                    onChange={(e) => setPayInForm({...payInForm, account_id: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  >
                    <option value="">Select destination account</option>
                    {accounts.map((account) => (
                      <option key={account.id} value={account.id}>
                        {account.account_name} ({account.account_number})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Amount *
                  </label>
                  <input
                    type="number"
                    required
                    min="0.01"
                    step="0.01"
                    value={payInForm.amount}
                    onChange={(e) => setPayInForm({...payInForm, amount: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="0.00"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Description *
                  </label>
                  <input
                    type="text"
                    required
                    value={payInForm.description}
                    onChange={(e) => setPayInForm({...payInForm, description: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="Purpose of transaction"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Notes (Optional)
                  </label>
                  <textarea
                    rows={3}
                    value={payInForm.notes}
                    onChange={(e) => setPayInForm({...payInForm, notes: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="Additional notes"
                  />
                </div>

                <button
                  type="submit"
                  disabled={isPayingIn}
                  className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-green-600 hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isPayingIn ? <LoadingSpinner size="small" color="white" /> : 'Initiate Pay In'}
                </button>
              </form>
            </div>
          )}

          {/* Pay Out Tab */}
          {activeTab === 'payout' && (
            <div>
              <div className="mb-4">
                <h3 className="text-lg font-medium text-gray-900">Pay Out to Mobile Money</h3>
                <p className="text-sm text-gray-600">Transfer money from your bank account to a mobile money wallet</p>
              </div>
              
              <form onSubmit={handlePayOut} className="space-y-4 max-w-lg">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    From Bank Account *
                  </label>
                  <select
                    required
                    value={payOutForm.account_id}
                    onChange={(e) => setPayOutForm({...payOutForm, account_id: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  >
                    <option value="">Select source account</option>
                    {accounts.map((account) => (
                      <option key={account.id} value={account.id}>
                        {account.account_name} ({account.account_number}) - {formatCurrency(account.available_balance, account.currency)}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Mobile Money Provider *
                  </label>
                  <select
                    required
                    value={payOutForm.provider}
                    onChange={(e) => setPayOutForm({...payOutForm, provider: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  >
                    {Object.entries(providers).map(([key, provider]) => (
                      <option key={key} value={key} disabled={!provider.available}>
                        {provider.name} {!provider.available && '(Unavailable)'}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Recipient Mobile Number *
                  </label>
                  <input
                    type="tel"
                    required
                    value={payOutForm.mobile_number}
                    onChange={(e) => setPayOutForm({...payOutForm, mobile_number: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="e.g., 0541234567"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Amount *
                  </label>
                  <input
                    type="number"
                    required
                    min="0.01"
                    step="0.01"
                    value={payOutForm.amount}
                    onChange={(e) => setPayOutForm({...payOutForm, amount: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="0.00"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Description *
                  </label>
                  <input
                    type="text"
                    required
                    value={payOutForm.description}
                    onChange={(e) => setPayOutForm({...payOutForm, description: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="Purpose of transaction"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Notes (Optional)
                  </label>
                  <textarea
                    rows={3}
                    value={payOutForm.notes}
                    onChange={(e) => setPayOutForm({...payOutForm, notes: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="Additional notes"
                  />
                </div>

                <button
                  type="submit"
                  disabled={isPayingOut}
                  className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isPayingOut ? <LoadingSpinner size="small" color="white" /> : 'Initiate Pay Out'}
                </button>
              </form>
            </div>
          )}

          {/* History Tab */}
          {activeTab === 'history' && (
            <div>
              <div className="mb-4">
                <h3 className="text-lg font-medium text-gray-900">Mobile Money Transaction History</h3>
                <p className="text-sm text-gray-600">Your recent mobile money transactions</p>
              </div>

              {transactions.length === 0 ? (
                <div className="text-center py-8">
                  <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 18h.01M8 21h8a2 2 0 002-2V5a2 2 0 00-2-2H8a2 2 0 00-2 2v14a2 2 0 002 2z" />
                  </svg>
                  <h3 className="mt-2 text-sm font-medium text-gray-900">No mobile money transactions</h3>
                  <p className="mt-1 text-sm text-gray-500">Your mobile money transaction history will appear here.</p>
                </div>
              ) : (
                <div className="space-y-4">
                  {transactions.map((transaction: any) => (
                    <div key={transaction.id} className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                      <div className="flex items-center space-x-3">
                        {getProviderLogo(transaction.provider)}
                        <div>
                          <p className="text-sm font-medium text-gray-900">{transaction.description}</p>
                          <p className="text-sm text-gray-500">{transaction.mobile_number}</p>
                          <p className="text-xs text-gray-400">{formatDate(transaction.created_at)}</p>
                        </div>
                      </div>
                      <div className="text-right">
                        <p className={`text-sm font-medium ${
                          transaction.transaction_type === 'pay_in' ? 'text-green-600' : 'text-blue-600'
                        }`}>
                          {transaction.transaction_type === 'pay_in' ? '+' : '-'}
                          {formatCurrency(transaction.amount, transaction.currency)}
                        </p>
                        <p className={`text-xs capitalize ${
                          transaction.status === 'completed' ? 'text-green-600' :
                          transaction.status === 'pending' ? 'text-yellow-600' : 'text-red-600'
                        }`}>
                          {transaction.status}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default MobileMoneyPage;