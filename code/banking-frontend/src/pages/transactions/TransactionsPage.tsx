import React, { useState, useEffect } from 'react';
import { transactionsAPI, accountsAPI } from '../../services/api';
import type { Transaction, Account } from '../../services/api';
import LoadingSpinner from '../../components/UI/LoadingSpinner';
import toast from 'react-hot-toast';

interface RecipientAccount {
  account_id: number;
  account_number: string;
  account_name: string;
  account_type: string;
  currency: string;
  owner: {
    full_name: string;
    phone: string;
    email: string;
  };
  can_receive_transfer: boolean;
}

const TransactionsPage: React.FC = () => {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showTransferModal, setShowTransferModal] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [transferFormData, setTransferFormData] = useState({
    from_account_id: '',
    search_value: '',
    amount: '',
    description: '',
    notes: ''
  });
  const [recipientAccount, setRecipientAccount] = useState<RecipientAccount | null>(null);
  const [isLookingUp, setIsLookingUp] = useState(false);
  const [isTransferring, setIsTransferring] = useState(false);
  const [filters, setFilters] = useState({
    type: '',
    status: '',
    limit: 10,
    page: 1
  });

  useEffect(() => {
    fetchTransactions();
    fetchAccounts();
  }, [filters]);

  const fetchTransactions = async () => {
    try {
      const response = await transactionsAPI.getTransactions(filters);
      setTransactions(response.transactions);
    } catch (error) {
      toast.error('Failed to load transactions');
    } finally {
      setIsLoading(false);
    }
  };

  const fetchAccounts = async () => {
    try {
      const response = await accountsAPI.getAccounts();
      setAccounts(response.accounts);
    } catch (error) {
      toast.error('Failed to load accounts');
    }
  };

  // Smart auto-search that detects account number or phone number
  const handleSearchValueChange = async (value: string) => {
    setTransferFormData({...transferFormData, search_value: value});
    setRecipientAccount(null);

    // Auto-detect and search when 10 digits are entered
    if (value.length === 10) {
      // Check if it's a Ghana phone number (starts with 0, followed by valid network codes)
      if (/^0(2[0-9]|5[0-9]|24|25|26|27|28|29|54|55|56|57|59)\d{7}$/.test(value)) {
        console.log('Detected Ghana phone number:', value);
        await lookupAccount(value, 'phone', true);
      }
      // Check if it's all digits (could be account number)
      else if (/^\d{10}$/.test(value)) {
        console.log('Detected account number:', value);
        await lookupAccount(value, 'account_number', true);
      }
    }
  };

  const lookupAccount = async (searchValue: string, searchType: 'account_number' | 'phone', silent = false) => {
    if (!searchValue.trim()) {
      if (!silent) toast.error('Please enter an account number or phone number');
      return;
    }

    setIsLookingUp(true);
    if (!silent) setRecipientAccount(null);

    try {
      const response = await transactionsAPI.lookupAccount({
        search_value: searchValue,
        search_type: searchType
      });

      setRecipientAccount(response.account);
      if (!silent) {
        toast.success(`Account found: ${response.account.owner.full_name}`);
      }
    } catch (error: any) {
      const message = error.response?.data?.message || 'Account lookup failed';
      if (!silent) {
        toast.error(message);
      }
      setRecipientAccount(null);
    } finally {
      setIsLookingUp(false);
    }
  };

  const handleTransferSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!transferFormData.from_account_id) {
      toast.error('Please select your account to transfer from');
      return;
    }

    if (!recipientAccount) {
      toast.error('Please search and select a destination account');
      return;
    }

    if (!transferFormData.amount || parseFloat(transferFormData.amount) <= 0) {
      toast.error('Please enter a valid amount');
      return;
    }

    if (!transferFormData.description.trim()) {
      toast.error('Please enter a description');
      return;
    }

    const selectedFromAccount = accounts.find(acc => acc.id === parseInt(transferFormData.from_account_id));
    const amount = parseFloat(transferFormData.amount);
    const fee = 2.00; // Fixed transfer fee
    const total = amount + fee;

    if (selectedFromAccount && total > selectedFromAccount.available_balance) {
      toast.error(`Insufficient funds. Available balance: GHS ${selectedFromAccount.available_balance}`);
      return;
    }

    // Show confirmation dialog instead of submitting directly
    setShowConfirmation(true);
  };

  const handleConfirmTransfer = async () => {
    setIsTransferring(true);
    setShowConfirmation(false);

    try {
      await transactionsAPI.transfer({
        from_account_id: parseInt(transferFormData.from_account_id),
        to_account_number: recipientAccount!.account_number,
        amount: parseFloat(transferFormData.amount),
        description: transferFormData.description,
        notes: transferFormData.notes
      });
      
      setShowTransferModal(false);
      setTransferFormData({
        from_account_id: '',
        search_value: '',
        amount: '',
        description: '',
        notes: ''
      });
      setRecipientAccount(null);
      toast.success(`Transfer of GHS ${transferFormData.amount} completed successfully to ${recipientAccount!.owner.full_name}!`);
      fetchTransactions(); // Refresh transactions
    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Transfer failed');
    } finally {
      setIsTransferring(false);
    }
  };

  const handleCancelTransfer = () => {
    setShowConfirmation(false);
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

  const getTransactionIcon = (type: string) => {
    switch (type) {
      case 'transfer':
        return (
          <svg className="w-5 h-5 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
          </svg>
        );
      case 'deposit':
        return (
          <svg className="w-5 h-5 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 6v6m0 0v6m0-6h6m-6 0H6" />
          </svg>
        );
      case 'withdrawal':
        return (
          <svg className="w-5 h-5 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 12H4" />
          </svg>
        );
      default:
        return (
          <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1" />
          </svg>
        );
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'bg-green-100 text-green-800';
      case 'pending':
        return 'bg-yellow-100 text-yellow-800';
      case 'failed':
        return 'bg-red-100 text-red-800';
      case 'cancelled':
        return 'bg-gray-100 text-gray-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  const isIncomingTransaction = (transaction: Transaction) => {
    // For deposits, it's always incoming
    if (transaction.transaction_type === 'deposit') {
      return true;
    }
    
    // For transfers, check if the user's account is the recipient
    if (transaction.transaction_type === 'transfer' && transaction.to_account_id) {
      const userAccountIds = accounts.map(acc => acc.id);
      return userAccountIds.includes(transaction.to_account_id);
    }
    
    // For withdrawals and other outgoing transactions
    return false;
  };

  const selectedFromAccount = accounts.find(acc => acc.id === parseInt(transferFormData.from_account_id));

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-64">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Transactions</h1>
          <p className="mt-1 text-sm text-gray-500">
            View your transaction history and make transfers
          </p>
        </div>
        <button
          onClick={() => setShowTransferModal(true)}
          className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-primary-600 hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500"
        >
          Make Transfer
        </button>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label htmlFor="type-filter" className="block text-sm font-medium text-gray-700 mb-1">
              Transaction Type
            </label>
            <select
              id="type-filter"
              value={filters.type}
              onChange={(e) => setFilters({...filters, type: e.target.value, page: 1})}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="">All Types</option>
              <option value="transfer">Transfer</option>
              <option value="deposit">Deposit</option>
              <option value="withdrawal">Withdrawal</option>
              <option value="mobile_money">Mobile Money</option>
              <option value="interbank">Interbank Transfer</option>
            </select>
          </div>

          <div>
            <label htmlFor="status-filter" className="block text-sm font-medium text-gray-700 mb-1">
              Status
            </label>
            <select
              id="status-filter"
              value={filters.status}
              onChange={(e) => setFilters({...filters, status: e.target.value, page: 1})}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="">All Statuses</option>
              <option value="completed">Completed</option>
              <option value="pending">Pending</option>
              <option value="failed">Failed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>

          <div>
            <label htmlFor="limit-filter" className="block text-sm font-medium text-gray-700 mb-1">
              Results Per Page
            </label>
            <select
              id="limit-filter"
              value={filters.limit}
              onChange={(e) => setFilters({...filters, limit: parseInt(e.target.value), page: 1})}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="10">10</option>
              <option value="25">25</option>
              <option value="50">50</option>
              <option value="100">100</option>
            </select>
          </div>

          <div className="flex items-end">
            <button
              onClick={() => setFilters({type: '', status: '', limit: 10, page: 1})}
              className="w-full px-4 py-2 border border-gray-300 rounded-md text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              Clear Filters
            </button>
          </div>
        </div>
      </div>

      {/* Transactions List */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        {transactions.length === 0 ? (
          <div className="text-center py-12">
            <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
            </svg>
            <h3 className="mt-2 text-sm font-medium text-gray-900">No transactions found</h3>
            <p className="mt-1 text-sm text-gray-500">Your transaction history will appear here.</p>
            <div className="mt-6">
              <button
                onClick={() => setShowTransferModal(true)}
                className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-primary-600 hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500"
              >
                Make a Transfer
              </button>
            </div>
          </div>
        ) : (
          <div className="overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Transaction History</h3>
            </div>
            <div className="divide-y divide-gray-200">
              {transactions.map((transaction) => (
                <div key={transaction.id} className="p-6 hover:bg-gray-50">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-4">
                      <div className="flex-shrink-0">
                        <div className="w-10 h-10 bg-gray-100 rounded-full flex items-center justify-center">
                          {getTransactionIcon(transaction.transaction_type)}
                        </div>
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-gray-900 truncate">
                          {transaction.description}
                        </p>
                        <div className="flex items-center space-x-2 mt-1">
                          <span className="text-sm text-gray-500">
                            {transaction.reference_number}
                          </span>
                          <span className="text-gray-300">•</span>
                          <span className="text-sm text-gray-500">
                            {formatDate(transaction.created_at)}
                          </span>
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4">
                      <div className="text-right">
                        <p className={`text-sm font-medium ${
                          isIncomingTransaction(transaction) 
                            ? 'text-green-600' 
                            : 'text-red-600'
                        }`}>
                          {isIncomingTransaction(transaction) ? '+' : '-'}
                          {formatCurrency(transaction.amount, transaction.currency)}
                        </p>
                        {transaction.fee > 0 && (
                          <p className="text-xs text-gray-500">
                            Fee: {formatCurrency(transaction.fee, transaction.currency)}
                          </p>
                        )}
                      </div>
                      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium capitalize ${getStatusColor(transaction.status)}`}>
                        {transaction.status}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Transfer Modal */}
      {showTransferModal && (
        <div className="fixed inset-0 z-50 overflow-y-auto">
          <div className="flex items-center justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
            <div className="fixed inset-0 transition-opacity" aria-hidden="true">
              <div className="absolute inset-0 bg-gray-500 opacity-75" onClick={() => setShowTransferModal(false)}></div>
            </div>

            <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg sm:w-full">
              <form onSubmit={handleTransferSubmit}>
                <div className="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
                  <div className="sm:flex sm:items-start">
                    <div className="w-full">
                      <h3 className="text-lg leading-6 font-medium text-gray-900 mb-4">
                        New Money Transfer
                      </h3>
                      <div className="space-y-4">
                        <div>
                          <label htmlFor="from_account" className="block text-sm font-medium text-gray-700 mb-1">
                            From Account *
                          </label>
                          <select
                            id="from_account"
                            required
                            value={transferFormData.from_account_id}
                            onChange={(e) => setTransferFormData({...transferFormData, from_account_id: e.target.value})}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                          >
                            <option value="">Select an account</option>
                            {accounts.map((account) => (
                              <option key={account.id} value={account.id}>
                                {account.account_name} ({account.account_number}) - {formatCurrency(account.available_balance, account.currency)}
                              </option>
                            ))}
                          </select>
                        </div>

                        <div>
                          <label htmlFor="search_value" className="block text-sm font-medium text-gray-700 mb-1">
                            Account Number or Phone Number *
                          </label>
                          <div className="relative">
                            <input
                              type="text"
                              id="search_value"
                              required
                              value={transferFormData.search_value}
                              onChange={(e) => handleSearchValueChange(e.target.value)}
                              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                              placeholder="Enter account number (e.g., 1234567890) or Ghana phone (e.g., 0244123456)"
                            />
                            {isLookingUp && (
                              <div className="absolute right-3 top-3">
                                <LoadingSpinner size="small" />
                              </div>
                            )}
                          </div>
                          <p className="text-xs text-gray-500 mt-1">
                            Smart search: detects if you're entering an account number (10 digits) or phone number (0XXXXXXXXX or +233XXXXXXXXX)
                          </p>
                          {recipientAccount && (
                            <div className="mt-2 p-3 bg-green-50 border border-green-200 rounded-md">
                              <div className="flex items-center">
                                <svg className="w-5 h-5 text-green-600 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                                </svg>
                                <div>
                                  <p className="text-sm font-medium text-green-800">
                                    {recipientAccount.owner.full_name}
                                  </p>
                                  <p className="text-xs text-green-600">
                                    {recipientAccount.account_number} • {recipientAccount.owner.phone}
                                  </p>
                                </div>
                              </div>
                            </div>
                          )}
                        </div>

                        <div>
                          <label htmlFor="amount" className="block text-sm font-medium text-gray-700 mb-1">
                            Amount *
                          </label>
                          <input
                            type="number"
                            id="amount"
                            required
                            min="0.01"
                            step="0.01"
                            value={transferFormData.amount}
                            onChange={(e) => setTransferFormData({...transferFormData, amount: e.target.value})}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                            placeholder="0.00"
                          />
                        </div>

                        <div>
                          <label htmlFor="description" className="block text-sm font-medium text-gray-700 mb-1">
                            Description *
                          </label>
                          <input
                            type="text"
                            id="description"
                            required
                            value={transferFormData.description}
                            onChange={(e) => setTransferFormData({...transferFormData, description: e.target.value})}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                            placeholder="e.g., Payment for services"
                          />
                        </div>

                        <div>
                          <label htmlFor="notes" className="block text-sm font-medium text-gray-700 mb-1">
                            Notes (Optional)
                          </label>
                          <textarea
                            id="notes"
                            rows={3}
                            value={transferFormData.notes}
                            onChange={(e) => setTransferFormData({...transferFormData, notes: e.target.value})}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                            placeholder="Additional notes or reference information"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse">
                  <button
                    type="submit"
                    disabled={!recipientAccount || isLookingUp}
                    className="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-primary-600 text-base font-medium text-white hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:ml-3 sm:w-auto sm:text-sm disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    Continue to Confirmation
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowTransferModal(false)}
                    className="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Dialog */}
      {showConfirmation && recipientAccount && selectedFromAccount && (
        <div className="fixed inset-0 z-50 overflow-y-auto">
          <div className="flex items-center justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
            <div className="fixed inset-0 transition-opacity" aria-hidden="true">
              <div className="absolute inset-0 bg-gray-500 opacity-75"></div>
            </div>

            <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-2xl sm:w-full">
              <div className="bg-white px-6 pt-6 pb-4">
                <div className="flex items-center mb-4">
                  <div className="flex-shrink-0">
                    <svg className="w-6 h-6 text-primary-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
                    </svg>
                  </div>
                  <h3 className="text-lg leading-6 font-medium text-gray-900 ml-3">
                    Confirm Money Transfer
                  </h3>
                </div>
                
                <div className="bg-blue-50 border border-blue-200 rounded-md p-4 mb-6">
                  <p className="text-sm text-blue-800">
                    Please verify all details before confirming this transfer. This action cannot be undone.
                  </p>
                </div>

                <div className="space-y-6">
                  <div>
                    <h4 className="text-lg font-medium text-primary-600 mb-3">Transfer Details</h4>
                    
                    {/* From Account Details */}
                    <div className="bg-gray-50 rounded-lg p-4 mb-4">
                      <p className="text-sm font-medium text-gray-600 mb-2">From Account</p>
                      <p className="text-sm"><strong>Account:</strong> {selectedFromAccount.account_number}</p>
                      <p className="text-sm"><strong>Name:</strong> {selectedFromAccount.account_name}</p>
                      <p className="text-sm"><strong>Current Balance:</strong> {formatCurrency(selectedFromAccount.available_balance, selectedFromAccount.currency)}</p>
                    </div>

                    {/* To Account Details */}
                    <div className="bg-green-50 rounded-lg p-4 mb-4">
                      <p className="text-sm font-medium text-gray-600 mb-2">To Account</p>
                      <p className="text-sm"><strong>Recipient:</strong> {recipientAccount.owner.full_name}</p>
                      <p className="text-sm"><strong>Account:</strong> {recipientAccount.account_number}</p>
                      <p className="text-sm"><strong>Phone:</strong> {recipientAccount.owner.phone}</p>
                      <p className="text-sm"><strong>Bank:</strong> Community One Bank</p>
                    </div>

                    {/* Amount Details */}
                    <div className="bg-yellow-50 rounded-lg p-4">
                      <p className="text-sm font-medium text-gray-600 mb-2">Transfer Summary</p>
                      <div className="space-y-1">
                        <div className="flex justify-between text-sm">
                          <span>Transfer Amount:</span>
                          <span>{formatCurrency(parseFloat(transferFormData.amount))}</span>
                        </div>
                        <div className="flex justify-between text-sm">
                          <span>Transfer Fee:</span>
                          <span>{formatCurrency(2.00)}</span>
                        </div>
                        <div className="flex justify-between text-sm font-medium border-t pt-1">
                          <span>Total Amount:</span>
                          <span>{formatCurrency(parseFloat(transferFormData.amount) + 2.00)}</span>
                        </div>
                        <div className="flex justify-between text-sm text-green-600 font-medium">
                          <span>Remaining Balance:</span>
                          <span>{formatCurrency(selectedFromAccount.available_balance - (parseFloat(transferFormData.amount) + 2.00))}</span>
                        </div>
                      </div>
                    </div>

                    <div className="mt-4">
                      <p className="text-sm text-gray-600"><strong>Description:</strong> {transferFormData.description}</p>
                      {transferFormData.notes && (
                        <p className="text-sm text-gray-600 mt-1"><strong>Notes:</strong> {transferFormData.notes}</p>
                      )}
                    </div>
                  </div>
                </div>
              </div>
              
              <div className="bg-gray-50 px-6 py-4 sm:flex sm:flex-row-reverse">
                <button
                  type="button"
                  onClick={handleConfirmTransfer}
                  disabled={isTransferring}
                  className="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-6 py-3 bg-primary-600 text-base font-medium text-white hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:ml-3 sm:w-auto sm:text-sm disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isTransferring ? <LoadingSpinner size="small" color="white" /> : 'Confirm Transfer'}
                </button>
                <button
                  type="button"
                  onClick={handleCancelTransfer}
                  disabled={isTransferring}
                  className="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-6 py-3 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:mt-0 sm:w-auto sm:text-sm"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default TransactionsPage;