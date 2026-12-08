"use client";

import { useEffect, useState } from "react";
import {
  BookOpen,
  ChevronDown,
  ChevronUp,
  Eye,
  FileText,
  RefreshCw,
  Search,
  SlidersHorizontal,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Input,
  LoadingSkeleton,
  Modal,
  Select,
  Textarea,
} from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

interface KnowledgeDoc {
  id: string;
  title: string;
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  version: number;
  status: string;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

function mapDocStatus(raw: string): "Ready" | "Processing" | "Failed" {
  const s = (raw || "").toUpperCase();
  if (s === "INDEXED" || s === "READY") return "Ready";
  if (s === "FAILED" || s === "ERROR") return "Failed";
  return "Processing";
}

export default function KnowledgeBasePage() {
  const { showToast } = useToast();

  const [documents, setDocuments] = useState<KnowledgeDoc[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");

  // Upload / Re-upload modal states
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [uploadMode, setUploadMode] = useState<"file" | "text">("file");
  const [file, setFile] = useState<File | null>(null);
  const [docTitle, setDocTitle] = useState("");
  const [textContent, setTextContent] = useState("");
  const [textFileType, setTextFileType] = useState("md");
  const [submitting, setSubmitting] = useState(false);

  // Preview & Delete confirmation states
  const [previewDoc, setPreviewDoc] = useState<KnowledgeDoc | null>(null);
  const [previewExcerpts, setPreviewExcerpts] = useState<any[]>([]);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<KnowledgeDoc | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Progressive disclosure: optional Advanced Settings
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [testQuery, setTestQuery] = useState("What is our return window?");
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [searching, setSearching] = useState(false);

  const loadDocuments = async () => {
    setLoading(true);
    try {
      const res = await api.listDocuments(1, 50);
      setDocuments(res.data || []);
    } catch {
      showToast("Sign in to view and manage store documents.", "info");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDocuments();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleOpenUpload = (prefillTitle = "") => {
    setDocTitle(prefillTitle);
    setFile(null);
    setTextContent("");
    setUploadModalOpen(true);
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (uploadMode === "file") {
        if (!file) {
          showToast("Please select a supported document file.", "error");
          setSubmitting(false);
          return;
        }
        const fd = new FormData();
        fd.append("file", file);
        if (docTitle.trim()) fd.append("title", docTitle.trim());
        await api.uploadDocument(fd);
      } else {
        if (!docTitle.trim() || !textContent.trim()) {
          showToast("Please provide both title and document text.", "error");
          setSubmitting(false);
          return;
        }
        await api.ingestText({
          title: docTitle.trim(),
          content: textContent.trim(),
          file_type: textFileType,
        });
      }
      showToast("Document uploaded and ready for Aria.", "success");
      setUploadModalOpen(false);
      await loadDocuments();
    } catch (err: any) {
      showToast(err?.message || "Failed to upload document.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteDocument(deleteTarget.id);
      showToast(`Deleted "${deleteTarget.title}".`, "success");
      setDeleteTarget(null);
      await loadDocuments();
    } catch (err: any) {
      showToast(err?.message || "Failed to delete document.", "error");
    } finally {
      setDeleting(false);
    }
  };

  const handlePreview = async (doc: KnowledgeDoc) => {
    setPreviewDoc(doc);
    setPreviewExcerpts([]);
    setPreviewLoading(true);
    try {
      const res = await api.testSearch(doc.title);
      const matches = (res.data || []).filter(
        (r: any) =>
          r.document_id === doc.id ||
          (r.document_title || "").toLowerCase() === doc.title.toLowerCase()
      );
      setPreviewExcerpts(matches.length > 0 ? matches : (res.data || []).slice(0, 3));
    } catch {}
    finally {
      setPreviewLoading(false);
    }
  };

  const handleAdvancedTestSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!testQuery.trim()) return;
    setSearching(true);
    try {
      const res = await api.testSearch(testQuery.trim());
      setSearchResults(res.data || []);
    } catch {
      showToast("Search test failed.", "error");
    } finally {
      setSearching(false);
    }
  };

  const filteredDocs = documents.filter((doc) => {
    const friendly = mapDocStatus(doc.status);
    const matchesStatus = statusFilter === "ALL" || friendly === statusFilter;
    const matchesSearch =
      !searchTerm ||
      doc.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      doc.file_name.toLowerCase().includes(searchTerm.toLowerCase());
    return matchesStatus && matchesSearch;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Knowledge Base</h1>
          <p className="text-sm text-slate-600 mt-1">
            Manage the information Aria uses to answer customer questions.
          </p>
        </div>

        <Button onClick={() => handleOpenUpload("")}>
          <Upload className="w-4 h-4" />
          Upload Documents
        </Button>
      </div>

      {/* Supported Formats Summary & Search/Filters */}
      <Card className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex-1 max-w-md">
          <Input
            placeholder="Search documents by title or filename..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            leftIcon={<Search className="w-4 h-4" />}
          />
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="w-44">
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by status"
            >
              <option value="ALL">All Statuses</option>
              <option value="Ready">Ready</option>
              <option value="Processing">Processing</option>
              <option value="Failed">Failed</option>
            </Select>
          </div>
          <span className="text-xs text-slate-500">
            Supported: PDF, DOCX, TXT, CSV, HTML, Markdown
          </span>
        </div>
      </Card>

      {/* Documents Table */}
      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : filteredDocs.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="w-5 h-5" />}
          title="No knowledge documents found"
          description="Upload your return policy, shipping guide, or sizing FAQ so Aria can answer shoppers accurately."
          action={
            <Button size="sm" onClick={() => handleOpenUpload("")}>
              <Upload className="w-3.5 h-3.5" />
              Upload Documents
            </Button>
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-medium text-slate-500">
                <tr>
                  <th className="py-3 px-5">Document Name</th>
                  <th className="py-3 px-4">Upload Date</th>
                  <th className="py-3 px-4">Processing Status</th>
                  <th className="py-3 px-4">Last Updated</th>
                  <th className="py-3 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredDocs.map((doc) => {
                  const statusLabel = mapDocStatus(doc.status);
                  const badgeVariant =
                    statusLabel === "Ready"
                      ? "success"
                      : statusLabel === "Failed"
                      ? "danger"
                      : "blue";
                  return (
                    <tr key={doc.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="py-3.5 px-5">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-lg bg-slate-100 text-slate-600 flex items-center justify-center shrink-0">
                            <FileText className="w-4 h-4" />
                          </div>
                          <div>
                            <p className="font-medium text-slate-900">{doc.title}</p>
                            <p className="text-xs text-slate-500">
                              {doc.file_name} • {doc.file_type.toUpperCase()}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                        {formatDate(doc.created_at)}
                      </td>
                      <td className="py-3.5 px-4">
                        <Badge variant={badgeVariant}>{statusLabel}</Badge>
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                        {formatDate(doc.updated_at)}
                      </td>
                      <td className="py-3.5 px-5">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => handlePreview(doc)}
                            title="Preview document"
                            className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-600 hover:text-slate-900"
                          >
                            <Eye className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleOpenUpload(doc.title)}
                            title="Re-upload new version"
                            className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-600 hover:text-slate-900"
                          >
                            <RefreshCw className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(doc)}
                            title="Delete document"
                            className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-rose-50 text-slate-500 hover:text-rose-600"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Optional Collapsed Advanced Settings */}
      <Card>
        <button
          type="button"
          onClick={() => setShowAdvanced((s) => !s)}
          className="w-full px-5 py-4 flex items-center justify-between text-left hover:bg-slate-50 transition-colors rounded-xl"
        >
          <div className="flex items-center gap-2.5">
            <SlidersHorizontal className="w-4 h-4 text-slate-500" />
            <div>
              <span className="text-sm font-semibold text-slate-900 block">
                Advanced Settings &amp; Answer Lookup Test
              </span>
              <span className="text-xs text-slate-500">
                Optional technical search diagnostics for administrators
              </span>
            </div>
          </div>
          {showAdvanced ? (
            <ChevronUp className="w-4 h-4 text-slate-500" />
          ) : (
            <ChevronDown className="w-4 h-4 text-slate-500" />
          )}
        </button>

        {showAdvanced && (
          <div className="px-5 pb-5 pt-2 border-t border-slate-100 space-y-4">
            <p className="text-xs text-slate-600">
              Test what passages Aria retrieves across your uploaded knowledge base for a given customer question.
            </p>
            <form onSubmit={handleAdvancedTestSearch} className="flex flex-col sm:flex-row gap-2.5">
              <Input
                value={testQuery}
                onChange={(e) => setTestQuery(e.target.value)}
                placeholder="Enter sample question..."
              />
              <Button type="submit" variant="secondary" loading={searching} className="shrink-0">
                Test Lookup
              </Button>
            </form>

            {searchResults.length > 0 && (
              <div className="space-y-2.5 pt-2">
                {searchResults.map((res, idx) => (
                  <div
                    key={idx}
                    className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-900">{res.document_title}</span>
                      <span className="font-mono text-slate-500">
                        {res.retrieval_method} • {(Number(res.score || 0) * 100).toFixed(0)}% match
                      </span>
                    </div>
                    <p className="text-slate-600 leading-relaxed">{res.content}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </Card>

      {/* Upload / Re-upload Modal */}
      <Modal
        open={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        title="Upload Documents"
        description="Supported formats: PDF, DOCX, TXT, CSV, HTML, and Markdown"
      >
        <div className="space-y-4">
          <div className="flex gap-2 p-1 rounded-lg bg-slate-100 w-fit">
            <button
              type="button"
              onClick={() => setUploadMode("file")}
              className={`px-3 py-1.5 rounded-md text-xs font-medium ${
                uploadMode === "file" ? "bg-white text-slate-900 shadow-card" : "text-slate-600"
              }`}
            >
              Upload File
            </button>
            <button
              type="button"
              onClick={() => setUploadMode("text")}
              className={`px-3 py-1.5 rounded-md text-xs font-medium ${
                uploadMode === "text" ? "bg-white text-slate-900 shadow-card" : "text-slate-600"
              }`}
            >
              Paste Text
            </button>
          </div>

          <form onSubmit={handleUploadSubmit} className="space-y-4">
            <Input
              label="Document Name"
              value={docTitle}
              onChange={(e) => setDocTitle(e.target.value)}
              placeholder="e.g. Return & Exchange Policy"
            />

            {uploadMode === "file" ? (
              <div className="border-2 border-dashed border-slate-200 rounded-xl p-5 text-center bg-slate-50">
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.csv,.html,.md"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-slate-200 file:bg-white file:text-slate-700 file:font-medium"
                />
                <p className="text-[11px] text-slate-500 mt-2">
                  Uploading with the same document name updates Aria&apos;s knowledge cleanly.
                </p>
              </div>
            ) : (
              <>
                <Select
                  label="Format"
                  value={textFileType}
                  onChange={(e) => setTextFileType(e.target.value)}
                >
                  <option value="md">Markdown (.md)</option>
                  <option value="txt">Plain Text (.txt)</option>
                  <option value="html">HTML (.html)</option>
                  <option value="csv">CSV (.csv)</option>
                </Select>
                <Textarea
                  label="Document Content"
                  rows={5}
                  required
                  value={textContent}
                  onChange={(e) => setTextContent(e.target.value)}
                  placeholder="Paste your store policy, warranty details, or shipping guide..."
                />
              </>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" size="sm" onClick={() => setUploadModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" size="sm" loading={submitting}>
                Upload Document
              </Button>
            </div>
          </form>
        </div>
      </Modal>

      {/* Preview Modal */}
      <Modal
        open={Boolean(previewDoc)}
        onClose={() => setPreviewDoc(null)}
        title={previewDoc?.title || "Document Preview"}
        description={previewDoc ? `${previewDoc.file_name} • Last updated ${formatDate(previewDoc.updated_at)}` : undefined}
      >
        {previewDoc && (
          <div className="space-y-4">
            <div className="flex items-center justify-between text-xs bg-slate-50 border border-slate-200 rounded-lg px-3.5 py-2.5">
              <span>Status: <strong>{mapDocStatus(previewDoc.status)}</strong></span>
              <span>Version {previewDoc.version} • {previewDoc.chunk_count} indexed section(s)</span>
            </div>

            {previewLoading ? (
              <LoadingSkeleton rows={2} />
            ) : previewExcerpts.length > 0 ? (
              <div className="space-y-2.5 max-h-72 overflow-y-auto">
                {previewExcerpts.map((ex, idx) => (
                  <div key={idx} className="p-3 rounded-lg border border-slate-200 text-xs text-slate-700 leading-relaxed">
                    {ex.content}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                No indexed excerpts matched preview search. Full raw file download requires backend endpoint <code className="font-mono">GET /knowledge/documents/&#123;id&#125;/content</code>.
              </p>
            )}
          </div>
        )}
      </Modal>

      {/* Delete Confirmation */}
      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        title="Delete document?"
        message={`Aria will immediately stop referencing "${deleteTarget?.title}" when answering customer questions.`}
        confirmLabel="Delete Document"
        danger
        loading={deleting}
      />
    </div>
  );
}
