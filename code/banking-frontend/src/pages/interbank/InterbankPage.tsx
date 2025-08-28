import React, { useState, useEffect } from 'react';
import { interbankAPI, accountsAPI } from '../../services/api';
import type { Account, BankInfo, TransferType } from '../../services/api';
import LoadingSpinner from '../../components/UI/LoadingSpinner';
import toast from 'react-hot-toast';

const InterbankPage: React.FC = () => {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [transferTypes, setTransferTypes] = useState<Record<string, TransferType>>({});
  const [transactions, setTransactions] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'transfer' | 'history'>('transfer');
  
  // Transfer form state
  const [transferForm, setTransferForm] = useState({
    transfer_type: 'swift',
    amount: '',
    from_account_id: '',
    beneficiary_bank_name: '',
    beneficiary_bank_code: '',
    beneficiary_name: '',
    beneficiary_account_number: '',
    beneficiary_address: '',
    purpose_of_payment: '',
    payment_details: ''
  });
  const [isTransferring, setIsTransferring] = useState(false);
  const [searchResults, setSearchResults] = useState<BankInfo[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [feeEstimate, setFeeEstimate] = useState<any>(null);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [accountsResponse, transferTypesResponse, transactionsResponse] = await Promise.all([
        accountsAPI.getAccounts(),
        interbankAPI.getTransferTypes(),
        interbankAPI.getTransactions({ limit: 10 })
      ]);

      setAccounts(accountsResponse.accounts);
      setTransferTypes(transferTypesResponse.transfer_types);
      setTransactions(transactionsResponse.transactions || []);
    } catch (error) {
      toast.error('Failed to load interbank transfer data');
    } finally {
      setIsLoading(false);
    }
  };

  const searchBanks = async (query: string) => {
    if (query.length < 3) {
      setSearchResults([]);
      return;
    }

    setIsSearching(true);
    try {
      const response = await interbankAPI.searchBanks({
        query,
        transfer_type: transferForm.transfer_type
      });
      setSearchResults(response.banks);
    } catch (error) {
      toast.error('Failed to search banks');
    } finally {
      setIsSearching(false);
    }
  };

  const calculateFees = async () => {
    if (!transferForm.transfer_type || !transferForm.amount) return;

    try {
      const response = await interbankAPI.calculateFees({
        transfer_type: transferForm.transfer_type,
        amount: parseFloat(transferForm.amount)
      });
      setFeeEstimate(response);
    } catch (error) {
      console.error('Failed to calculate fees');
    }
  };

  useEffect(() => {
    if (transferForm.transfer_type && transferForm.amount) {
      calculateFees();
    }
  }, [transferForm.transfer_type, transferForm.amount]);

  const selectBank = (bank: BankInfo) => {
    setTransferForm({
      ...transferForm,
      beneficiary_bank_name: bank.name,
      beneficiary_bank_code: bank.bank_code
    });
    setSearchResults([]);
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsTransferring(true);

    try {
      await interbankAPI.initiateTransfer({
        transfer_type: transferForm.transfer_type,
        amount: parseFloat(transferForm.amount),
        from_account_id: parseInt(transferForm.from_account_id),
        beneficiary_bank_name: transferForm.beneficiary_bank_name,
        beneficiary_bank_code: transferForm.beneficiary_bank_code,
        beneficiary_name: transferForm.beneficiary_name,
        beneficiary_account_number: transferForm.beneficiary_account_number,
        beneficiary_address: transferForm.beneficiary_address,
        purpose_of_payment: transferForm.purpose_of_payment,
        payment_details: transferForm.payment_details
      });

      setTransferForm({
        transfer_type: 'swift',
        amount: '',
        from_account_id: '',
        beneficiary_bank_name: '',
        beneficiary_bank_code: '',
        beneficiary_name: '',
        beneficiary_account_number: '',
        beneficiary_address: '',
        purpose_of_payment: '',
        payment_details: ''
      });
      setFeeEstimate(null);
      toast.success('Interbank transfer initiated successfully!');
      fetchData(); // Refresh data
    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Transfer failed');
    } finally {
      setIsTransferring(false);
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

  const getTransferTypeIcon = (type: string) => {
    switch (type) {
      case 'swift':
        return (
          <div className="w-8 h-8 bg-blue-100 rounded-full flex items-center justify-center">
            <svg className="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
            </svg>
          </div>
        );
      case 'ach':
        return (
          <div className="w-8 h-8 bg-green-100 rounded-full flex items-center justify-center">
            <svg className="w-4 h-4 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>
        );
      case 'rtgs':
        return (
          <div className="w-8 h-8 bg-purple-100 rounded-full flex items-center justify-center">
            <svg className="w-4 h-4 text-purple-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z" />
            </svg>
          </div>
        );
      default:
        return (
          <div className="w-8 h-8 bg-gray-100 rounded-full flex items-center justify-center">
            <svg className="w-4 h-4 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
            </svg>
          </div>
        );
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-96">
        <LoadingSpinner size="large" text="Loading interbank transfer services..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Interbank Transfers</h1>
        <p className="text-gray-600 mt-1">Send money to accounts at other banks worldwide</p>
      </div>

      {/* Transfer Types Overview */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {Object.entries(transferTypes).map(([key, type]) => (
          <div key={key} className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
            <div className="flex items-center space-x-3">
              {getTransferTypeIcon(key)}
              <div>
                <h3 className="text-sm font-medium text-gray-900 uppercase">{key}</h3>
                <p className="text-xs text-gray-500">{type.processing_time}</p>
              </div>
            </div>
            <div className="mt-3">
              <p className="text-xs text-gray-600">{type.description}</p>
              <p className="text-xs text-gray-500 mt-1">
                Limits: {formatCurrency(type.min_amount)} - {formatCurrency(type.max_amount)}
              </p>
            </div>
          </div>
        ))}
      </div>

      {/* Tab Navigation */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="border-b border-gray-200">
          <nav className="-mb-px flex space-x-8 px-6">
            {[
              { id: 'transfer', name: 'New Transfer', icon: '🏦' },
              { id: 'history', name: 'Transfer History', icon: '📋' }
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
          {/* Transfer Tab */}
          {activeTab === 'transfer' && (
            <div>
              <div className="mb-6">
                <h3 className="text-lg font-medium text-gray-900">Initiate Interbank Transfer</h3>
                <p className="text-sm text-gray-600">Send money to accounts at other banks</p>
              </div>

              <form onSubmit={handleTransfer} className="space-y-6 max-w-2xl">
                {/* Transfer Details */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Transfer Type *
                    </label>
                    <select
                      required
                      value={transferForm.transfer_type}
                      onChange={(e) => setTransferForm({...transferForm, transfer_type: e.target.value})}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    >
                      {Object.entries(transferTypes).map(([key, type]) => (
                        <option key={key} value={key}>
                          {key.toUpperCase()} - {type.processing_time}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      From Account *
                    </label>
                    <select
                      required
                      value={transferForm.from_account_id}
                      onChange={(e) => setTransferForm({...transferForm, from_account_id: e.target.value})}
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
                    value={transferForm.amount}
                    onChange={(e) => setTransferForm({...transferForm, amount: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    placeholder="0.00"
                  />
                </div>

                {/* Beneficiary Bank Search */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Beneficiary Bank *
                  </label>
                  <div className="relative">
                    <input
                      type="text"
                      value={transferForm.beneficiary_bank_name}
                      onChange={(e) => {
                        setTransferForm({...transferForm, beneficiary_bank_name: e.target.value});
                        searchBanks(e.target.value);
                      }}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      placeholder="Search for bank..."
                      required
                    />
                    {isSearching && (
                      <div className="absolute right-3 top-2">
                        <LoadingSpinner size="small" />
                      </div>
                    )}
                  </div>
                  {searchResults.length > 0 && (
                    <div className="mt-1 max-h-40 overflow-y-auto bg-white border border-gray-300 rounded-md shadow-lg">
                      {searchResults.map((bank) => (
                        <button
                          key={bank.bank_code}
                          type="button"
                          onClick={() => selectBank(bank)}
                          className="w-full text-left px-3 py-2 hover:bg-gray-100 text-sm"
                        >
                          <div className="font-medium">{bank.name}</div>
                          <div className="text-xs text-gray-500">{bank.country} - {bank.swift_code}</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Bank Code/SWIFT Code
                  </label>
                  <input
                    type="text"
                    value={transferForm.beneficiary_bank_code}
                    onChange={(e) => setTransferForm({...transferForm, beneficiary_bank_code: e.target.value})}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500 bg-gray-50"
                    placeholder="Auto-filled when bank is selected"
                    readOnly
                  />
                </div>

                {/* Beneficiary Details */}
                <div className="border-t pt-6">
                  <h4 className="text-md font-medium text-gray-900 mb-4">Beneficiary Details</h4>
                  
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-1">
                        Beneficiary Name *
                      </label>
                      <input
                        type="text"
                        required
                        value={transferForm.beneficiary_name}
                        onChange={(e) => setTransferForm({...transferForm, beneficiary_name: e.target.value})}
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                        placeholder="Full name as on account"
                      />
                    </div>

                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-1">
                        Beneficiary Account Number *
                      </label>
                      <input
                        type="text"
                        required
                        value={transferForm.beneficiary_account_number}
                        onChange={(e) => setTransferForm({...transferForm, beneficiary_account_number: e.target.value})}
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                        placeholder="Account number"
                      />
                    </div>
                  </div>

                  <div className="mt-4">
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Beneficiary Address
                    </label>
                    <textarea
                      rows={3}
                      value={transferForm.beneficiary_address}
                      onChange={(e) => setTransferForm({...transferForm, beneficiary_address: e.target.value})}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      placeholder="Beneficiary address (required for some transfer types)"
                    />
                  </div>
                </div>

                {/* Payment Purpose */}
                <div className="border-t pt-6">
                  <h4 className="text-md font-medium text-gray-900 mb-4">Payment Details</h4>
                  
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Purpose of Payment *
                    </label>
                    <select
                      required
                      value={transferForm.purpose_of_payment}
                      onChange={(e) => setTransferForm({...transferForm, purpose_of_payment: e.target.value})}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                    >
                      <option value="">Select purpose</option>
                      <option value="personal_transfer">Personal Transfer</option>
                      <option value="business_payment">Business Payment</option>
                      <option value="investment">Investment</option>
                      <option value="education">Education</option>
                      <option value="medical">Medical Expenses</option>
                      <option value="family_support">Family Support</option>
                      <option value="other">Other</option>
                    </select>
                  </div>

                  <div className="mt-4">
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Payment Details
                    </label>
                    <textarea
                      rows={3}
                      value={transferForm.payment_details}
                      onChange={(e) => setTransferForm({...transferForm, payment_details: e.target.value})}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      placeholder="Additional payment details or reference"
                    />
                  </div>
                </div>

                {/* Fee Estimate */}
                {feeEstimate && (
                  <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                    <h4 className="text-sm font-medium text-blue-900 mb-2">Fee Estimate</h4>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div>
                        <span className="text-blue-700">Transfer Amount:</span>
                        <span className="ml-2 font-medium">{formatCurrency(parseFloat(transferForm.amount))}</span>
                      </div>
                      <div>
                        <span className="text-blue-700">Transfer Fee:</span>
                        <span className="ml-2 font-medium">{formatCurrency(feeEstimate.fee)}</span>
                      </div>
                      <div className="col-span-2 border-t border-blue-200 pt-2">
                        <span className="text-blue-900 font-medium">Total Debit:</span>
                        <span className="ml-2 font-bold">{formatCurrency(feeEstimate.total_amount)}</span>
                      </div>
                    </div>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={isTransferring}
                  className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-primary-600 hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isTransferring ? <LoadingSpinner size="small" color="white" /> : 'Initiate Transfer'}
                </button>
              </form>
            </div>
          )}

          {/* History Tab */}
          {activeTab === 'history' && (
            <div>
              <div className="mb-4">
                <h3 className="text-lg font-medium text-gray-900">Interbank Transfer History</h3>
                <p className="text-sm text-gray-600">Your recent interbank transfers</p>
              </div>

              {transactions.length === 0 ? (
                <div className="text-center py-8">
                  <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
                  </svg>
                  <h3 className="mt-2 text-sm font-medium text-gray-900">No interbank transfers</h3>
                  <p className="mt-1 text-sm text-gray-500">Your interbank transfer history will appear here.</p>
                </div>
              ) : (
                <div className="space-y-4">
                  {transactions.map((transaction: any) => (
                    <div key={transaction.id} className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                      <div className="flex items-center space-x-3">
                        {getTransferTypeIcon(transaction.transfer_type)}
                        <div>
                          <p className="text-sm font-medium text-gray-900">
                            {transaction.beneficiary_name} - {transaction.beneficiary_bank_name}
                          </p>
                          <p className="text-sm text-gray-500">{transaction.purpose_of_payment}</p>
                          <p className="text-xs text-gray-400">{formatDate(transaction.created_at)}</p>
                        </div>
                      </div>
                      <div className="text-right">
                        <p className="text-sm font-medium text-red-600">
                          -{formatCurrency(transaction.amount, transaction.currency)}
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

export default InterbankPage;