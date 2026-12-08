"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Bot, Save } from "lucide-react";
import { api } from "@/lib/api";
import { Button, Card, CardContent, CardHeader, CardTitle, Select, Textarea } from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

export default function AgentConfigPage() {
  const { showToast } = useToast();
  const [confidenceThreshold, setConfidenceThreshold] = useState(0.72);
  const [tone, setTone] = useState("friendly_professional");
  const [welcomeMessage, setWelcomeMessage] = useState(
    "Hi! I'm Aria, your store assistant. How can I help you today?"
  );
  const [autoEscalate, setAutoEscalate] = useState(true);
  const [piiScrubbing, setPiiScrubbing] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .getCurrentTenant()
      .then((res) => {
        const s = res.data?.settings;
        if (s) {
          if (typeof s.confidence_threshold === "number") setConfidenceThreshold(s.confidence_threshold);
          if (typeof s.bot_tone === "string") setTone(s.bot_tone);
          if (typeof s.welcome_message === "string") setWelcomeMessage(s.welcome_message);
          if (typeof s.auto_escalate_low_confidence === "boolean")
            setAutoEscalate(s.auto_escalate_low_confidence);
          if (typeof s.pii_scrubbing_enabled === "boolean") setPiiScrubbing(s.pii_scrubbing_enabled);
        }
      })
      .catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateCurrentTenant({
        settings: {
          bot_tone: tone,
          confidence_threshold: confidenceThreshold,
          welcome_message: welcomeMessage,
          auto_escalate_low_confidence: autoEscalate,
          pii_scrubbing_enabled: piiScrubbing,
        },
      });
      showToast("Assistant configuration saved.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to save configuration.", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <Link
            href="/admin/settings"
            className="text-xs font-medium text-slate-500 hover:text-slate-900 inline-flex items-center gap-1 mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Settings
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <Bot className="w-6 h-6 text-indigo-950" />
            Assistant Behavior
          </h1>
        </div>
        <Button onClick={handleSave} loading={saving}>
          <Save className="w-4 h-4" /> Save
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Greeting, Tone &amp; Safety Thresholds</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-4">
            <Select label="Tone" value={tone} onChange={(e) => setTone(e.target.value)}>
              <option value="friendly_professional">Warm &amp; Helpful</option>
              <option value="concise_direct">Brief &amp; Direct</option>
              <option value="technical_advisor">Detailed Product Specialist</option>
            </Select>
            <Textarea
              label="Welcome Greeting"
              rows={3}
              value={welcomeMessage}
              onChange={(e) => setWelcomeMessage(e.target.value)}
            />
            <div className="text-xs space-y-1">
              <div className="flex justify-between">
                <span className="font-medium text-slate-700">Grounding Threshold</span>
                <span className="font-mono">{Math.round(confidenceThreshold * 100)}%</span>
              </div>
              <input
                type="range"
                min={0.5}
                max={0.95}
                step={0.01}
                value={confidenceThreshold}
                onChange={(e) => setConfidenceThreshold(parseFloat(e.target.value))}
                className="w-full accent-indigo-950"
              />
            </div>
            <label className="flex items-center gap-2.5 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={autoEscalate}
                onChange={(e) => setAutoEscalate(e.target.checked)}
              />
              Escalate automatically when confidence is low
            </label>
            <label className="flex items-center gap-2.5 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={piiScrubbing}
                onChange={(e) => setPiiScrubbing(e.target.checked)}
              />
              Enable automatic card &amp; SSN redaction
            </label>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
