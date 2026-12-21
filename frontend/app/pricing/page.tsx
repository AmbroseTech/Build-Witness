import Link from "next/link";
import { CheckCircle2, ArrowRight } from "lucide-react";
import { Badge, Button, Card } from "@/components/ui/primitives";

const PLANS = [
  {
    name: "Free",
    price: "$0",
    period: "/month",
    desc: "For solo developers starting to document their build journey.",
    features: [
      "Up to 2 projects",
      "1 integration (GitHub)",
      "30 AI generations / month",
      "Build Journal & Markdown export",
      "1 public project journey page",
    ],
    cta: "Start Free",
    highlight: false,
  },
  {
    name: "Pro",
    price: "$29",
    period: "/month",
    desc: "For indie hackers and technical founders shipping weekly.",
    features: [
      "Up to 15 projects",
      "10 integrations (GitHub, GitLab, Linear, etc.)",
      "500 AI generations / month",
      "Personal Voice Engine & authenticity checker",
      "Scheduling, CSV analytics & AI Strategist",
    ],
    cta: "Start Pro",
    highlight: true,
  },
  {
    name: "Team",
    price: "$79",
    period: "/month",
    desc: "For engineering teams and devrel orgs building in public together.",
    features: [
      "Up to 100 projects",
      "50 integrations & shared workspaces",
      "2,500 AI generations / month",
      "Role-based access control & approval workflows",
      "Audit logs & team notifications",
    ],
    cta: "Start Team",
    highlight: false,
  },
];

export default function PricingPage() {
  return (
    <div className="min-h-screen bg-bw-bg bg-grid-pattern text-bw-text py-16 px-4 sm:px-6">
      <div className="max-w-6xl mx-auto space-y-12">
        <div className="text-center space-y-3">
          <Link href="/" className="text-xs text-bw-sky hover:underline">
            ← Back to BuildWitness
          </Link>
          <h1 className="text-3xl sm:text-5xl font-bold tracking-tight">
            Transparent pricing for authentic builders
          </h1>
          <p className="text-bw-secondary max-w-xl mx-auto text-sm sm:text-base">
            Start free with real GitHub sync and deterministic fallback AI, or upgrade when your
            team needs higher limits and collaborative approvals.
          </p>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {PLANS.map((plan) => (
            <Card
              key={plan.name}
              className={`p-7 flex flex-col justify-between space-y-6 ${
                plan.highlight ? "border-bw-indigo shadow-glow" : ""
              }`}
            >
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-lg font-semibold">{plan.name}</h2>
                  {plan.highlight && (
                    <Badge className="bg-bw-indigo/20 text-indigo-300 border-bw-indigo/40">
                      Most Popular
                    </Badge>
                  )}
                </div>
                <div className="flex items-baseline gap-1">
                  <span className="text-4xl font-bold">{plan.price}</span>
                  <span className="text-sm text-bw-muted">{plan.period}</span>
                </div>
                <p className="text-sm text-bw-secondary">{plan.desc}</p>
                <ul className="space-y-2.5 pt-2 text-sm text-bw-secondary">
                  {plan.features.map((feat) => (
                    <li key={feat} className="flex items-start gap-2">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                      <span>{feat}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link href="/register" className="block">
                <Button className="w-full" variant={plan.highlight ? "primary" : "secondary"}>
                  {plan.cta} <ArrowRight className="w-4 h-4" />
                </Button>
              </Link>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
