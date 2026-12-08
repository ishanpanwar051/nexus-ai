"use client";

import { useState } from "react";
import {
  AlertCircle,
  ExternalLink,
  PackageCheck,
  Search,
  ShieldCheck,
  Truck,
} from "lucide-react";
import { api } from "@/lib/api";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui";

interface OrderLineItem {
  title: string;
  quantity: number;
  price: string;
  sku?: string;
}

interface Fulfillment {
  tracking_company?: string;
  tracking_number?: string;
  tracking_url?: string;
  status?: string;
}

interface VerifiedOrder {
  order_number: string;
  customer_email: string;
  created_at?: string;
  financial_status: string;
  fulfillment_status: string;
  total_price: string;
  currency: string;
  line_items: OrderLineItem[];
  fulfillments: Fulfillment[];
  shipping_address?: {
    city?: string;
    province?: string;
    country?: string;
  };
}

export default function OrdersPage() {
  const [orderNumber, setOrderNumber] = useState("1001");
  const [customerEmail, setCustomerEmail] = useState("alice@example.com");
  const [phoneLast4, setPhoneLast4] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [order, setOrder] = useState<VerifiedOrder | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setVerifying(true);
    setErrorMsg(null);
    setOrder(null);

    try {
      const res = await api.verifyOrder({
        order_number: orderNumber.trim(),
        customer_email: customerEmail.trim() || undefined,
        customer_phone_last4: phoneLast4.trim() || undefined,
      });
      if (res.data) {
        setOrder(res.data);
      } else {
        setErrorMsg("Order not found or verification failed.");
      }
    } catch (err: any) {
      setErrorMsg(
        err?.message ||
          "Verification failed. Check that the order number matches the customer's email or phone."
      );
    } finally {
      setVerifying(false);
    }
  };

  const fulfillmentBadge = (status: string) => {
    const s = (status || "").toLowerCase();
    if (s.includes("deliver") || s === "fulfilled") return "success";
    if (s.includes("transit") || s.includes("ship")) return "blue";
    return "warning";
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Orders</h1>
        <p className="text-sm text-slate-600 mt-1">
          Look up verified customer orders, fulfillment progress, and carrier tracking links.
        </p>
      </div>

      {/* Privacy Notice */}
      <div className="p-4 rounded-xl bg-blue-50 border border-blue-200 flex items-start gap-3 text-xs text-slate-700">
        <ShieldCheck className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
        <span>
          Customer identity verification is always enforced: an order number must match the shopper&apos;s email address or phone last 4 digits before shipment details are shown.
        </span>
      </div>

      {/* Order Lookup Card */}
      <Card className="p-5">
        <form onSubmit={handleVerify} className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <Input
            label="Order Number"
            required
            value={orderNumber}
            onChange={(e) => setOrderNumber(e.target.value)}
            placeholder="e.g. 1001"
          />
          <Input
            label="Customer Email"
            type="email"
            value={customerEmail}
            onChange={(e) => setCustomerEmail(e.target.value)}
            placeholder="alice@example.com"
          />
          <Input
            label="Phone Last 4 Digits (Optional)"
            maxLength={4}
            value={phoneLast4}
            onChange={(e) => setPhoneLast4(e.target.value)}
            placeholder="4567"
          />
          <Button type="submit" loading={verifying} className="w-full">
            <Search className="w-4 h-4" /> Look Up Order
          </Button>
        </form>
      </Card>

      {errorMsg && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-xs text-rose-700">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {!order && !errorMsg && (
        <EmptyState
          icon={<PackageCheck className="w-5 h-5" />}
          title="Enter an order to inspect"
          description="Verify order #1001 (alice@example.com) or look up a customer order from your connected store."
        />
      )}

      {order && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-medium text-slate-500">
                <tr>
                  <th className="py-3 px-5">Order Number</th>
                  <th className="py-3 px-4">Customer</th>
                  <th className="py-3 px-4">Order Date</th>
                  <th className="py-3 px-4">Payment Status</th>
                  <th className="py-3 px-4">Fulfillment Status</th>
                  <th className="py-3 px-5">Tracking</th>
                </tr>
              </thead>
              <tbody>
                <tr className="border-b border-slate-100">
                  <td className="py-3.5 px-5 font-semibold text-slate-900">
                    #{order.order_number}
                  </td>
                  <td className="py-3.5 px-4 text-slate-700">{order.customer_email || "—"}</td>
                  <td className="py-3.5 px-4 text-xs text-slate-600">
                    {order.created_at ? new Date(order.created_at).toLocaleDateString() : "Recent"}
                  </td>
                  <td className="py-3.5 px-4">
                    <Badge variant={order.financial_status === "paid" ? "success" : "neutral"}>
                      {order.financial_status}
                    </Badge>
                  </td>
                  <td className="py-3.5 px-4">
                    <Badge variant={fulfillmentBadge(order.fulfillment_status)}>
                      {order.fulfillment_status}
                    </Badge>
                  </td>
                  <td className="py-3.5 px-5 text-xs">
                    {order.fulfillments?.[0]?.tracking_number ? (
                      <div className="flex items-center gap-2">
                        <Truck className="w-3.5 h-3.5 text-slate-500" />
                        <span className="font-mono text-slate-800">
                          {order.fulfillments[0].tracking_company
                            ? `${order.fulfillments[0].tracking_company}: `
                            : ""}
                          {order.fulfillments[0].tracking_number}
                        </span>
                        {order.fulfillments[0].tracking_url && (
                          <a
                            href={order.fulfillments[0].tracking_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-blue-600 hover:underline inline-flex items-center gap-0.5"
                          >
                            Track <ExternalLink className="w-3 h-3" />
                          </a>
                        )}
                      </div>
                    ) : (
                      <span className="text-slate-400">Not assigned yet</span>
                    )}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          {/* Line Items Summary */}
          <div className="p-5 bg-slate-50/50 space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Items in Order ({order.line_items?.length || 0})
            </h3>
            <div className="bg-white border border-slate-200 rounded-lg divide-y divide-slate-100">
              {(order.line_items || []).map((item, idx) => (
                <div key={idx} className="px-4 py-2.5 flex items-center justify-between text-xs">
                  <div>
                    <span className="font-medium text-slate-900">
                      {item.quantity}× {item.title}
                    </span>
                    {item.sku && (
                      <span className="text-slate-400 font-mono ml-2">({item.sku})</span>
                    )}
                  </div>
                  <span className="font-medium text-slate-800">
                    ${item.price} {order.currency}
                  </span>
                </div>
              ))}
              <div className="px-4 py-2.5 flex items-center justify-between text-xs font-semibold bg-slate-50 text-slate-900">
                <span>Order Total</span>
                <span>
                  ${order.total_price} {order.currency}
                </span>
              </div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
