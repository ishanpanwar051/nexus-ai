const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface ApiResponse<T = any> {
  success: boolean;
  message: string;
  data: T;
  errors?: string[];
}

export interface PaginatedResponse<T = any> {
  success: boolean;
  data: T[];
  pagination: {
    total: number;
    page: number;
    limit: number;
    total_pages: number;
  };
}

class ApiClient {
  private getAccessToken(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem("nexus_access_token");
  }

  private setTokens(access: string, refresh: string) {
    if (typeof window === "undefined") return;
    localStorage.setItem("nexus_access_token", access);
    localStorage.setItem("nexus_refresh_token", refresh);
  }

  private clearTokens() {
    if (typeof window === "undefined") return;
    localStorage.removeItem("nexus_access_token");
    localStorage.removeItem("nexus_refresh_token");
    localStorage.removeItem("nexus_user");
  }

  async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const token = this.getAccessToken();
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };

    if (token && !headers["Authorization"]) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    if (!headers["Content-Type"] && !(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }

    let response = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers,
    });

    // Auto-refresh token if 401 Unauthorized
    if (response.status === 401 && typeof window !== "undefined") {
      const refreshToken = localStorage.getItem("nexus_refresh_token");
      if (refreshToken) {
        try {
          const refreshRes = await fetch(`${API_BASE}/auth/refresh`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ refresh_token: refreshToken }),
          });
          if (refreshRes.ok) {
            const data = await refreshRes.json();
            this.setTokens(data.data.access_token, data.data.refresh_token);
            headers["Authorization"] = `Bearer ${data.data.access_token}`;
            response = await fetch(`${API_BASE}${endpoint}`, {
              ...options,
              headers,
            });
          } else {
            this.clearTokens();
          }
        } catch {
          this.clearTokens();
        }
      }
    }

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.message || "An error occurred with your request.");
    }

    return data;
  }

  // --- Auth ---
  async login(credentials: any) {
    const res = await this.request<ApiResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(credentials),
    });
    this.setTokens(res.data.access_token, res.data.refresh_token);
    return res.data;
  }

  async registerTenant(payload: any) {
    return this.request<ApiResponse>("/tenants", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getMe() {
    return this.request<ApiResponse>("/auth/me");
  }

  logout() {
    this.clearTokens();
    if (typeof window !== "undefined") {
      window.location.href = "/login";
    }
  }

  // --- Tenants ---
  async getCurrentTenant() {
    return this.request<ApiResponse>("/tenants/current");
  }

  async updateCurrentTenant(payload: any) {
    return this.request<ApiResponse>("/tenants/current", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  // --- Knowledge Base ---
  async listDocuments(page = 1, limit = 20) {
    return this.request<PaginatedResponse>(`/knowledge/documents?page=${page}&limit=${limit}`);
  }

  async uploadDocument(formData: FormData) {
    return this.request<ApiResponse>("/knowledge/upload", {
      method: "POST",
      body: formData,
    });
  }

  async ingestText(payload: { title: string; content: string; file_type: string }) {
    return this.request<ApiResponse>("/knowledge/text", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async deleteDocument(docId: string) {
    return this.request<ApiResponse>(`/knowledge/documents/${docId}`, {
      method: "DELETE",
    });
  }

  async testSearch(q: string) {
    return this.request<ApiResponse>(`/knowledge/search?q=${encodeURIComponent(q)}`);
  }

  // --- Shopify ---
  async listProducts(q?: string) {
    const query = q ? `?q=${encodeURIComponent(q)}` : "";
    return this.request<ApiResponse>(`/shopify/products${query}`);
  }

  async getShopifyStatus() {
    return this.request<ApiResponse>("/shopify/status");
  }

  async connectShopifyStore(shopDomain: string) {
    return this.request<ApiResponse>("/shopify/connect", {
      method: "POST",
      body: JSON.stringify({ shop_domain: shopDomain }),
    });
  }

  async getShopifyAuthUrl(shopDomain: string) {
    return this.request<ApiResponse<string>>(`/shopify/authorize?shop=${encodeURIComponent(shopDomain)}`);
  }

  async verifyOrder(query: { order_number: string; customer_email?: string; customer_phone_last4?: string }) {
    return this.request<ApiResponse>("/shopify/orders/verify", {
      method: "POST",
      body: JSON.stringify(query),
    });
  }

  // --- Conversations ---
  async getStorefrontConfig(tenantId?: string | null) {
    return this.request<ApiResponse>("/conversations/storefront-config", {
      headers: tenantId ? { "X-Tenant-ID": tenantId } : undefined,
    });
  }

  async createConversation(customerEmail?: string, tenantId?: string | null) {
    return this.request<ApiResponse>("/conversations", {
      method: "POST",
      headers: tenantId ? { "X-Tenant-ID": tenantId } : undefined,
      body: JSON.stringify({ customer_email: customerEmail }),
    });
  }

  async getConversation(id: string, tenantId?: string | null) {
    return this.request<ApiResponse>(`/conversations/${id}`, {
      headers: tenantId ? { "X-Tenant-ID": tenantId } : undefined,
    });
  }

  async sendMessage(convId: string, content: string, email?: string, tenantId?: string | null) {
    return this.request<ApiResponse>(`/conversations/${convId}/messages`, {
      method: "POST",
      headers: tenantId ? { "X-Tenant-ID": tenantId } : undefined,
      body: JSON.stringify({ content, customer_email: email }),
    });
  }

  async submitFeedback(convId: string, rating: number, tenantId?: string | null) {
    return this.request<ApiResponse>(`/conversations/${convId}/feedback`, {
      method: "POST",
      headers: tenantId ? { "X-Tenant-ID": tenantId } : undefined,
      body: JSON.stringify({ csat_rating: rating }),
    });
  }

  async listConversations(page = 1, limit = 20) {
    return this.request<PaginatedResponse>(`/conversations?page=${page}&limit=${limit}`);
  }

  // --- Tickets ---
  async listTickets(status?: string, priority?: string, page = 1) {
    let url = `/tickets?page=${page}`;
    if (status) url += `&status=${status}`;
    if (priority) url += `&priority=${priority}`;
    return this.request<PaginatedResponse>(url);
  }

  async updateTicket(ticketId: string, payload: any) {
    return this.request<ApiResponse>(`/tickets/${ticketId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  // --- Analytics & Security ---
  async getAnalyticsOverview() {
    return this.request<ApiResponse>("/analytics/overview");
  }

  async runRagEvaluation(topK = 3) {
    return this.request<ApiResponse>(`/analytics/evaluate-rag?top_k=${topK}`, {
      method: "POST",
    });
  }

  async runAgentEvaluation() {
    return this.request<ApiResponse>("/analytics/evaluate-agents", {
      method: "POST",
    });
  }

  async listEvaluationHistory(runType?: string) {
    const q = runType ? `?run_type=${encodeURIComponent(runType)}` : "";
    return this.request<ApiResponse>(`/analytics/evaluations${q}`);
  }

  async getExecutionTraces(status?: string, limit = 50) {
    let url = `/analytics/traces?limit=${limit}`;
    if (status) url += `&status=${encodeURIComponent(status)}`;
    return this.request<ApiResponse>(url);
  }

  // --- Human-in-the-Loop Approvals ---
  async listApprovals(status?: string, page = 1) {
    let url = `/approvals?page=${page}`;
    if (status && status !== "ALL") url += `&status=${encodeURIComponent(status)}`;
    return this.request<PaginatedResponse>(url);
  }

  async approveRequest(approvalId: string, executionNote?: string) {
    return this.request<ApiResponse>(`/approvals/${approvalId}/approve`, {
      method: "POST",
      body: JSON.stringify({ execution_note: executionNote || undefined }),
    });
  }

  async rejectRequest(approvalId: string, rejectionReason: string) {
    return this.request<ApiResponse>(`/approvals/${approvalId}/reject`, {
      method: "POST",
      body: JSON.stringify({ rejection_reason: rejectionReason }),
    });
  }

  async listSecurityEvents(page = 1) {
    return this.request<PaginatedResponse>(`/security/events?page=${page}`);
  }

  async scanText(text: string) {
    return this.request<ApiResponse>("/security/scan", {
      method: "POST",
      body: JSON.stringify({ text }),
    });
  }
}

export const api = new ApiClient();
