import React, { useState, useEffect } from 'react';
import { useSocket } from '../../context/SocketContext';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Button,
  Alert,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Chip,
  IconButton,
  Tooltip,
} from '@mui/material';
import {
  DataGrid,
  GridToolbar,
} from '@mui/x-data-grid';
import {
  CheckCircle as ApproveIcon,
  Cancel as RejectIcon,
  Refresh as RefreshIcon,
  Visibility as ViewIcon,
  Image as ImageIcon,
} from '@mui/icons-material';
import axios from 'axios';

const KycManagement = () => {
  const [pendingKyc, setPendingKyc] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedUser, setSelectedUser] = useState(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [actionType, setActionType] = useState('');
  const [reason, setReason] = useState('');
  const [processing, setProcessing] = useState(false);
  const [documentsDialog, setDocumentsDialog] = useState(false);
  const [selectedUserDocuments, setSelectedUserDocuments] = useState(null);
  const { transactionNotifications } = useSocket();

  useEffect(() => {
    fetchPendingKyc();
  }, []);

  // Refresh KYC data when transactions or account updates occur
  useEffect(() => {
    if (transactionNotifications.length > 0) {
      fetchPendingKyc();
    }
  }, [transactionNotifications]);

  const fetchPendingKyc = async () => {
    try {
      setLoading(true);
      // Fetch all users and filter for pending KYC
      const response = await axios.get('/api/admin/users');
      const usersData = response.data;
      const users = usersData.users || usersData || [];
      
      // Enrich users with document upload status
      const enrichedUsers = users.filter(user => user.kyc_status === 'pending').map(user => ({
        ...user,
        documents_uploaded: Boolean(user.ghana_card_front_path && user.ghana_card_back_path)
      }));
      
      setPendingKyc(enrichedUsers);
      setError('');
    } catch (err) {
      console.error('Error fetching pending KYC:', err);
      setError('Failed to load pending KYC verifications');
    } finally {
      setLoading(false);
    }
  };

  const handleAction = (user, action) => {
    setSelectedUser(user);
    setActionType(action);
    setDialogOpen(true);
    setReason('');
  };

  const handleViewDocuments = async (user) => {
    try {
      const response = await axios.get(`/api/admin/users/${user.id}/kyc`);
      setSelectedUserDocuments(response.data);
      setDocumentsDialog(true);
    } catch (err) {
      console.error('Error fetching user documents:', err);
      setError('Failed to load user documents');
    }
  };

  const handleConfirmAction = async () => {
    if (!selectedUser) return;

    try {
      setProcessing(true);
      const endpoint = `/api/admin/users/${selectedUser.id}/kyc/${actionType}`;
      const payload = actionType === 'reject' ? { reason } : {};
      
      await axios.post(endpoint, payload);
      
      setDialogOpen(false);
      setSelectedUser(null);
      setActionType('');
      setReason('');
      await fetchPendingKyc();
      
    } catch (err) {
      console.error(`Error ${actionType}ing KYC:`, err);
      setError(`Failed to ${actionType} KYC verification`);
    } finally {
      setProcessing(false);
    }
  };

  const columns = [
    { field: 'id', headerName: 'User ID', width: 100 },
    {
      field: 'fullName',
      headerName: 'Full Name',
      width: 200,
      valueGetter: (params) => {
        if (!params || !params.row) return '';
        return `${params.row.first_name || ''} ${params.row.last_name || ''}`;
      },
    },
    { field: 'email', headerName: 'Email', width: 250 },
    { field: 'phone', headerName: 'Phone', width: 150 },
    {
      field: 'kyc_submitted_at',
      headerName: 'Submitted',
      width: 150,
      valueFormatter: (params) => {
        if (!params || !params.value) return 'N/A';
        try {
          return new Date(params.value).toLocaleDateString();
        } catch (error) {
          return 'N/A';
        }
      },
    },
    {
      field: 'id_document_type',
      headerName: 'ID Type',
      width: 120,
      renderCell: (params) => {
        if (params.value) {
          return <Chip label={params.value} color="info" size="small" />;
        }
        return <Typography variant="body2" color="text.secondary">N/A</Typography>;
      },
    },
    { field: 'id_document_number', headerName: 'ID Number', width: 150 },
    {
      field: 'documents_uploaded',
      headerName: 'Documents',
      width: 120,
      renderCell: (params) => {
        const hasDocuments = params.row.documents_uploaded;
        return hasDocuments ? (
          <Chip 
            label="Uploaded" 
            color="success" 
            size="small" 
            icon={<ImageIcon />}
          />
        ) : (
          <Chip 
            label="Missing" 
            color="error" 
            size="small" 
          />
        );
      },
    },
    {
      field: 'actions',
      headerName: 'Actions',
      width: 200,
      sortable: false,
      renderCell: (params) => {
        const user = params.row;
        return (
          <Box>
            <Tooltip title="Approve KYC">
              <IconButton
                size="small"
                color="success"
                onClick={() => handleAction(user, 'approve')}
                sx={{ mr: 1 }}
              >
                <ApproveIcon />
              </IconButton>
            </Tooltip>
            <Tooltip title="View Documents">
              <IconButton
                size="small"
                color="primary"
                onClick={() => handleViewDocuments(user)}
                sx={{ mr: 1 }}
                disabled={!user.documents_uploaded}
              >
                <ViewIcon />
              </IconButton>
            </Tooltip>
            <Tooltip title="Reject KYC">
              <IconButton
                size="small"
                color="error"
                onClick={() => handleAction(user, 'reject')}
              >
                <RejectIcon />
              </IconButton>
            </Tooltip>
          </Box>
        );
      },
    },
  ];

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4" sx={{ fontWeight: 600 }}>
          KYC Verification
        </Typography>
        <Button
          variant="outlined"
          startIcon={<RefreshIcon />}
          onClick={fetchPendingKyc}
          disabled={loading}
        >
          Refresh
        </Button>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {pendingKyc.length === 0 && !loading && (
        <Alert severity="info" sx={{ mb: 3 }}>
          No pending KYC verifications found.
        </Alert>
      )}

      <Card>
        <CardContent>
          <Box sx={{ height: 600, width: '100%' }}>
            <DataGrid
              rows={pendingKyc}
              columns={columns}
              initialState={{
                pagination: {
                  paginationModel: {
                    pageSize: 10,
                  },
                },
              }}
              pageSizeOptions={[10, 25, 50]}
              loading={loading}
              disableRowSelectionOnClick
              slots={{ toolbar: GridToolbar }}
              slotProps={{
                toolbar: {
                  showQuickFilter: true,
                  quickFilterProps: { debounceMs: 500 },
                },
              }}
            />
          </Box>
        </CardContent>
      </Card>

      {/* Action Confirmation Dialog */}
      <Dialog open={dialogOpen} onClose={() => setDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>
          {actionType === 'approve' ? 'Approve KYC Verification' : 'Reject KYC Verification'}
        </DialogTitle>
        <DialogContent>
          <Typography variant="body1" gutterBottom>
            Are you sure you want to {actionType} KYC verification for{' '}
            <strong>{selectedUser?.first_name} {selectedUser?.last_name}</strong>?
          </Typography>
          
          {selectedUser && (
            <Box sx={{ mt: 2, p: 2, backgroundColor: 'grey.50', borderRadius: 1 }}>
              <Typography variant="body2" gutterBottom>
                <strong>Email:</strong> {selectedUser.email}
              </Typography>
              <Typography variant="body2" gutterBottom>
                <strong>Phone:</strong> {selectedUser.phone}
              </Typography>
              {selectedUser.id_document_type && (
                <Typography variant="body2" gutterBottom>
                  <strong>ID Type:</strong> {selectedUser.id_document_type}
                </Typography>
              )}
              {selectedUser.id_document_number && (
                <Typography variant="body2">
                  <strong>ID Number:</strong> {selectedUser.id_document_number}
                </Typography>
              )}
            </Box>
          )}
          
          {actionType === 'reject' && (
            <TextField
              fullWidth
              label="Reason for rejection"
              multiline
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              margin="normal"
              required
              helperText="Please provide a clear reason for rejection"
            />
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Cancel</Button>
          <Button
            onClick={handleConfirmAction}
            variant="contained"
            color={actionType === 'approve' ? 'success' : 'error'}
            disabled={processing || (actionType === 'reject' && !reason.trim())}
          >
            {processing ? 'Processing...' : `${actionType === 'approve' ? 'Approve' : 'Reject'}`}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Documents Viewing Dialog */}
      <Dialog open={documentsDialog} onClose={() => setDocumentsDialog(false)} maxWidth="md" fullWidth>
        <DialogTitle>
          Ghana Card Documents - {selectedUserDocuments?.full_name}
        </DialogTitle>
        <DialogContent>
          {selectedUserDocuments && (
            <Box>
              <Box sx={{ mb: 3, p: 2, backgroundColor: 'grey.50', borderRadius: 1 }}>
                <Typography variant="body2" gutterBottom>
                  <strong>Email:</strong> {selectedUserDocuments.email}
                </Typography>
                <Typography variant="body2" gutterBottom>
                  <strong>Phone:</strong> {selectedUserDocuments.phone}
                </Typography>
                <Typography variant="body2" gutterBottom>
                  <strong>Address:</strong> {selectedUserDocuments.address}
                </Typography>
                <Typography variant="body2" gutterBottom>
                  <strong>Uploaded:</strong> {selectedUserDocuments.document_uploaded_at ? 
                    new Date(selectedUserDocuments.document_uploaded_at).toLocaleString() : 'N/A'}
                </Typography>
              </Box>

              {selectedUserDocuments.documents_uploaded ? (
                <Box>
                  <Typography variant="h6" gutterBottom>
                    Ghana Card Images
                  </Typography>
                  <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
                    {selectedUserDocuments.ghana_card_front_path && (
                      <Box sx={{ flex: 1, minWidth: 300 }}>
                        <Typography variant="subtitle2" gutterBottom>
                          Front Side
                        </Typography>
                        <img
                          src={`/api/admin/documents/${selectedUserDocuments.ghana_card_front_path}`}
                          alt="Ghana Card Front"
                          style={{
                            width: '100%',
                            maxHeight: '300px',
                            objectFit: 'contain',
                            border: '1px solid #ddd',
                            borderRadius: '4px'
                          }}
                          onError={(e) => {
                            e.target.style.display = 'none';
                            e.target.nextSibling.style.display = 'block';
                          }}
                        />
                        <Typography 
                          variant="body2" 
                          color="error" 
                          sx={{ display: 'none', textAlign: 'center', mt: 1 }}
                        >
                          Failed to load image
                        </Typography>
                      </Box>
                    )}
                    {selectedUserDocuments.ghana_card_back_path && (
                      <Box sx={{ flex: 1, minWidth: 300 }}>
                        <Typography variant="subtitle2" gutterBottom>
                          Back Side
                        </Typography>
                        <img
                          src={`/api/admin/documents/${selectedUserDocuments.ghana_card_back_path}`}
                          alt="Ghana Card Back"
                          style={{
                            width: '100%',
                            maxHeight: '300px',
                            objectFit: 'contain',
                            border: '1px solid #ddd',
                            borderRadius: '4px'
                          }}
                          onError={(e) => {
                            e.target.style.display = 'none';
                            e.target.nextSibling.style.display = 'block';
                          }}
                        />
                        <Typography 
                          variant="body2" 
                          color="error" 
                          sx={{ display: 'none', textAlign: 'center', mt: 1 }}
                        >
                          Failed to load image
                        </Typography>
                      </Box>
                    )}
                  </Box>
                </Box>
              ) : (
                <Alert severity="warning">
                  No Ghana card documents have been uploaded for this user.
                </Alert>
              )}
            </Box>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDocumentsDialog(false)}>Close</Button>
          {selectedUserDocuments?.documents_uploaded && (
            <>
              <Button 
                onClick={() => {
                  setDocumentsDialog(false);
                  handleAction(selectedUserDocuments, 'reject');
                }}
                color="error"
                variant="outlined"
              >
                Reject KYC
              </Button>
              <Button 
                onClick={() => {
                  setDocumentsDialog(false);
                  handleAction(selectedUserDocuments, 'approve');
                }}
                color="success"
                variant="contained"
              >
                Approve KYC
              </Button>
            </>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default KycManagement;