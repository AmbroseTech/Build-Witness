import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Compass,
  GitBranch,
  Globe,
  ShieldCheck,
  Sparkles,
  Wand2,
} from "lucide-react";
import { Badge, Button, Card } from "@/components/ui/primitives";

const WORKFLOW_STEPS = [
  "BUILD",
  "CAPTURE",
  "UNDERSTAND",
  "DISCOVER",
  "CREATE",
  "REVIEW",
  "PUBLISH",
  "MEASURE",
  "IMPROVE",
];

const FEATURES = [
  {
    icon: GitBranch,
    title: "GitHub Activity Intelligence",
    desc: "Capture commits, pull requests, releases, issues, and webhooks — normalized, deduplicated, and grouped into meaningful work sessions.",
  },
  {
    icon: Sparkles,
    title: "Transparent Story Discovery",
    desc: "Score engineering work across technical depth, user value, milestone significance, and storytelling potential with explicit fact vs. interpretation labels.",
  },
  {
    icon: Wand2,
    title: "Personal Voice AI Content Studio",
    desc: "Generate authentic X threads, LinkedIn posts, Dev.to articles, changelogs, and newsletters grounded in your verified work and writing samples.",
  },
  {
    icon: BookOpen,
    title: "Structured Build Journal",
    desc: "Convert approved stories into Markdown engineering logs, weekly recaps, and exportable technical documentation.",
  },
  {
    icon: BarChart3,
    title: "Honest Audience Analytics",
    desc: "Import CSV performance metrics with preview, validation, duplicate detection, and undo — zero fabricated numbers or vanity guesses.",
  },
  {
    icon: Globe,
    title: "Public Build-in-Public Pages",
    desc: "Publish SEO-ready project journeys with milestones and approved stories while keeping private repos and internal notes strictly isolated.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-bw-bg bg-grid-pattern text-bw-text">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-bw-border/70 bg-bw-bg/80 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-bw-indigo to-bw-sky flex items-center justify-center text-white font-bold text-sm shadow-glow">
              BW
            </div>
            <span className="font-semibold tracking-tight text-bw-text">BuildWitness</span>
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-sm text-bw-secondary">
            <a href="#workflow" className="hover:text-bw-text transition-colors">Workflow</a>
            <a href="#features" className="hover:text-bw-text transition-colors">Capabilities</a>
            <a href="#trust" className="hover:text-bw-text transition-colors">Trust & Privacy</a>
            <Link href="/pricing" className="hover:text-bw-text transition-colors">Pricing</Link>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link href="/sign-in">
              <Button variant="ghost" size="sm">Sign In</Button>
            </Link>
            <Link href="/register">
              <Button size="sm">
                Start Building <ArrowRight className="w-3.5 h-3.5" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-20 pb-16 text-center space-y-8">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-bw-indigo/15 border border-bw-indigo/30 text-xs font-medium text-indigo-300">
          <Sparkles className="w-3.5 h-3.5" />
          AI-Powered Build-in-Public Intelligence & Personal Brand OS
        </div>

        <h1 className="text-4xl sm:text-6xl font-bold tracking-tight max-w-4xl mx-auto leading-[1.08]">
          Turn real engineering work into{" "}
          <span className="bg-gradient-to-r from-bw-indigo via-bw-sky to-emerald-400 bg-clip-text text-transparent">
            authentic stories & audience growth
          </span>
        </h1>

        <p className="text-base sm:text-lg text-bw-secondary max-w-2xl mx-auto leading-relaxed">
          BuildWitness connects to your GitHub repositories, discovers high-signal milestones,
          protects your private code, and crafts platform-tailored posts in your real voice —
          without inventing a single fake metric.
        </p>

        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          <Link href="/register">
            <Button size="lg" className="shadow-glow">
              Create Free Workspace <ArrowRight className="w-4 h-4" />
            </Button>
          </Link>
          <Link href="/overview">
            <Button size="lg" variant="secondary">
              Open Dashboard
            </Button>
          </Link>
          <Link href="/pricing">
            <Button size="lg" variant="outline">
              View Pricing
            </Button>
          </Link>
        </div>

        {/* Live product preview mockup */}
        <div className="pt-8 max-w-5xl mx-auto">
          <Card className="p-5 sm:p-6 text-left border-bw-indigo/30 bg-bw-surface/90">
            <div className="flex items-center justify-between border-b border-bw-border pb-4 mb-5">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-rose-500/80" />
                <span className="w-2.5 h-2.5 rounded-full bg-amber-400/80" />
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-400/80" />
                <span className="ml-2 text-xs text-bw-muted font-mono">
                  buildwitness.app / stories / pulseapi-v0-4-release
                </span>
              </div>
              <Badge className="bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
                Evidence Verified • Score 88/100
              </Badge>
            </div>

            <div className="grid md:grid-cols-3 gap-4">
              <div className="bg-bw-card border border-bw-border rounded-xl p-4 space-y-2">
                <div className="flex items-center gap-2 text-xs font-medium text-bw-sky">
                  <Activity className="w-4 h-4" /> 1. Captured GitHub Evidence
                </div>
                <p className="text-sm font-medium text-bw-text">PR #42: Async batch span ingestion</p>
                <p className="text-xs text-bw-secondary">
                  Merged to main • Release v0.4.0 tagged • Commit a1b2c3d verified from repository.
                </p>
              </div>
              <div className="bg-bw-card border border-bw-border rounded-xl p-4 space-y-2">
                <div className="flex items-center gap-2 text-xs font-medium text-indigo-300">
                  <Sparkles className="w-4 h-4" /> 2. Approved Build Story
                </div>
                <p className="text-sm font-medium text-bw-text">How we eliminated tail-latency spikes</p>
                <p className="text-xs text-bw-secondary">
                  Confirmed facts separated from AI interpretation. Ready for human review & sign-off.
                </p>
              </div>
              <div className="bg-bw-card border border-bw-border rounded-xl p-4 space-y-2">
                <div className="flex items-center gap-2 text-xs font-medium text-emerald-300">
                  <Compass className="w-4 h-4" /> 3. Voice-Matched X Thread
                </div>
                <p className="text-sm font-medium text-bw-text">“Quick build update: shipped v0.4.0...”</p>
                <p className="text-xs text-bw-secondary">
                  Authenticity check passed (96/100). Zero hype clichés. Ready for one-click scheduling.
                </p>
              </div>
            </div>
          </Card>
        </div>
      </section>

      {/* 9-step Workflow */}
      <section id="workflow" className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <div className="text-center mb-10">
          <h2 className="text-2xl sm:text-3xl font-semibold">The BuildWitness Loop</h2>
          <p className="text-sm text-bw-secondary mt-2">
            Every stage is traceable, reversible, and grounded in your real engineering work.
          </p>
        </div>
        <div className="flex flex-wrap justify-center gap-2">
          {WORKFLOW_STEPS.map((step, i) => (
            <div
              key={step}
              className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-bw-card border border-bw-border text-xs font-semibold tracking-wider text-bw-text"
            >
              <span className="text-bw-indigo font-mono">0{i + 1}</span>
              <span>{step}</span>
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section id="features" className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
          {FEATURES.map((f) => {
            const Icon = f.icon;
            return (
              <Card key={f.title} className="p-6 space-y-3 hover:border-bw-indigo/40 transition-colors">
                <div className="w-10 h-10 rounded-xl bg-bw-indigo/15 text-bw-indigo flex items-center justify-center">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="text-base font-semibold text-bw-text">{f.title}</h3>
                <p className="text-sm text-bw-secondary leading-relaxed">{f.desc}</p>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Trust & Honesty */}
      <section id="trust" className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <Card className="p-8 sm:p-10 border-emerald-500/20 bg-gradient-to-br from-bw-card to-bw-surface">
          <div className="flex items-center gap-2 text-emerald-400 text-xs font-semibold uppercase tracking-wider mb-3">
            <ShieldCheck className="w-4 h-4" /> Engineering Honesty & Privacy Guarantees
          </div>
          <h2 className="text-2xl font-semibold mb-6">Built for developers who hate fake hype</h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm text-bw-secondary">
            {[
              "Private repos never leak to public pages or AI without explicit consent.",
              "Stories separate confirmed facts, user context, and AI interpretations.",
              "Human approval required before any post is scheduled or published.",
              "Real CSV & provider analytics only — zero fabricated metrics.",
            ].map((line) => (
              <div key={line} className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>{line}</span>
              </div>
            ))}
          </div>
        </Card>
      </section>

      <footer className="border-t border-bw-border/70 py-10 text-center text-xs text-bw-muted">
        BuildWitness — Open-architecture Build-in-Public Intelligence Platform.
      </footer>
    </div>
  );
}
