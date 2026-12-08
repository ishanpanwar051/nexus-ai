"use client";

import { useEffect, useState } from "react";
import { Package, RefreshCw, Search, ShoppingBag } from "lucide-react";
import { api } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSkeleton,
  Modal,
} from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

interface ProductVariant {
  id: string;
  title: string;
  price: string;
  sku: string;
  inventory_quantity: number;
  available?: boolean;
}

interface ProductItem {
  id: string;
  title: string;
  description?: string;
  vendor?: string;
  product_type?: string;
  images?: string[];
  tags?: string[];
  variants: ProductVariant[];
}

export default function ProductsPage() {
  const { showToast } = useToast();
  const [products, setProducts] = useState<ProductItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedProduct, setSelectedProduct] = useState<ProductItem | null>(null);

  const fetchProducts = async (q?: string) => {
    setLoading(true);
    try {
      const res = await api.listProducts(q);
      setProducts(res.data || []);
    } catch (err: any) {
      showToast(err?.message || "Unable to fetch store catalog.", "error");
      setProducts([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const totalInventory = (p: ProductItem) =>
    (p.variants || []).reduce((acc, v) => acc + (Number(v.inventory_quantity) || 0), 0);

  const priceSummary = (p: ProductItem) => {
    const prices = (p.variants || [])
      .map((v) => parseFloat(v.price))
      .filter((n) => !Number.isNaN(n));
    if (!prices.length) return "—";
    const min = Math.min(...prices);
    const max = Math.max(...prices);
    return min === max ? `$${min.toFixed(2)}` : `$${min.toFixed(2)} – $${max.toFixed(2)}`;
  };

  const primarySku = (p: ProductItem) =>
    p.variants?.[0]?.sku || "—";

  const availabilityBadge = (p: ProductItem) => {
    const total = totalInventory(p);
    const anyAvailable = (p.variants || []).some((v) => v.available !== false && v.inventory_quantity > 0);
    if (!anyAvailable || total <= 0) return <Badge variant="danger">Out of stock</Badge>;
    if (total <= 5) return <Badge variant="warning">Low stock</Badge>;
    return <Badge variant="success">Available</Badge>;
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Products</h1>
          <p className="text-sm text-slate-600 mt-1">
            Browse product pricing, SKU codes, variants, and inventory levels available to Aria.
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={() => fetchProducts(searchQuery)} loading={loading}>
          <RefreshCw className="w-3.5 h-3.5" /> Sync Catalog
        </Button>
      </div>

      {/* Search Bar */}
      <Card className="p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            fetchProducts(searchQuery.trim());
          }}
          className="flex flex-col sm:flex-row gap-2.5 max-w-xl"
        >
          <Input
            placeholder="Search by product name, SKU, or category..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            leftIcon={<Search className="w-4 h-4" />}
          />
          <Button type="submit" size="md" loading={loading}>
            Search
          </Button>
        </form>
      </Card>

      {/* Catalog Table */}
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : products.length === 0 ? (
        <EmptyState
          icon={<ShoppingBag className="w-5 h-5" />}
          title="No products matched"
          description="Try a different search keyword or connect your Shopify storefront to sync your catalog."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-medium text-slate-500">
                <tr>
                  <th className="py-3 px-5">Product</th>
                  <th className="py-3 px-4">SKU</th>
                  <th className="py-3 px-4">Price</th>
                  <th className="py-3 px-4">Inventory</th>
                  <th className="py-3 px-4">Variants</th>
                  <th className="py-3 px-5">Availability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {products.map((p) => {
                  const inv = totalInventory(p);
                  return (
                    <tr
                      key={p.id}
                      onClick={() => setSelectedProduct(p)}
                      className="hover:bg-slate-50 cursor-pointer transition-colors"
                    >
                      <td className="py-3.5 px-5">
                        <div className="flex items-center gap-3">
                          {p.images?.[0] ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                              src={p.images[0]}
                              alt={p.title}
                              className="w-10 h-10 rounded-lg object-cover border border-slate-200 shrink-0"
                            />
                          ) : (
                            <div className="w-10 h-10 rounded-lg bg-slate-100 flex items-center justify-center text-slate-400 shrink-0">
                              <Package className="w-4 h-4" />
                            </div>
                          )}
                          <div className="min-w-0">
                            <p className="font-medium text-slate-900 truncate max-w-[240px]">
                              {p.title}
                            </p>
                            <p className="text-xs text-slate-500">
                              {p.product_type || p.vendor || "Catalog item"}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-slate-600">
                        {primarySku(p)}
                      </td>
                      <td className="py-3.5 px-4 font-medium text-slate-900 tabular-nums">
                        {priceSummary(p)}
                      </td>
                      <td className="py-3.5 px-4 text-slate-700 tabular-nums">{inv} in stock</td>
                      <td className="py-3.5 px-4">
                        <Badge variant="neutral">{p.variants?.length || 0} options</Badge>
                      </td>
                      <td className="py-3.5 px-5">{availabilityBadge(p)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Product Variant Details Modal */}
      <Modal
        open={Boolean(selectedProduct)}
        onClose={() => setSelectedProduct(null)}
        title={selectedProduct?.title || "Product Details"}
        description={selectedProduct?.vendor || selectedProduct?.product_type}
        maxWidthClass="max-w-2xl"
      >
        {selectedProduct && (
          <div className="space-y-4">
            {selectedProduct.description && (
              <p className="text-sm text-slate-600 leading-relaxed">
                {selectedProduct.description}
              </p>
            )}

            <div className="border border-slate-200 rounded-xl overflow-hidden">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2.5 px-4">Variant</th>
                    <th className="py-2.5 px-4">SKU</th>
                    <th className="py-2.5 px-4">Price</th>
                    <th className="py-2.5 px-4 text-right">Stock</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selectedProduct.variants.map((v) => (
                    <tr key={v.id}>
                      <td className="py-2.5 px-4 font-medium text-slate-900">{v.title}</td>
                      <td className="py-2.5 px-4 font-mono text-slate-600">{v.sku || "—"}</td>
                      <td className="py-2.5 px-4 text-slate-900">${v.price}</td>
                      <td className="py-2.5 px-4 text-right">
                        <Badge variant={v.inventory_quantity > 0 ? "success" : "danger"}>
                          {v.inventory_quantity > 0 ? `${v.inventory_quantity} left` : "Out of stock"}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
