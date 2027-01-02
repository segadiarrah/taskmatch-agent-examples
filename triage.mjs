// Run with Node.js 18+. All tickets are fictional. No network or API key.
const cases = [
  ["I have the invoice but the parcel is missing.", "delivery"],
  ["I have the parcel but the invoice is missing.", "billing"],
  ["J’ai la facture mais le colis manque.", "delivery"],
  ["J’ai le colis mais la facture manque.", "billing"],
  ["I was charged twice.", "billing"],
  ["J’ai été débité deux fois.", "billing"],
  ["My password reset link expired.", "access"],
  ["Mon lien de connexion a expiré.", "access"],
  ["My shipment is late.", "delivery"],
  ["Ma livraison est en retard.", "delivery"],
  ["I cannot sign in to download my invoice.", "access"],
  ["Connexion impossible pour télécharger ma facture.", "access"],
  ["The parcel is missing and I was charged twice.", "review"],
  ["Le colis manque et j’ai été débité deux fois.", "review"],
  ["Can someone help me?", "review"],
  ["Quelqu’un peut m’aider ?", "review"],
  ["My parcel never arrived.", "delivery"],
  ["My invoice never arrived.", "billing"],
  ["Mon colis n’est jamais arrivé.", "delivery"],
  ["Ma facture n’est jamais arrivée.", "billing"],
  ["My parcel never arrived and I was charged twice.", "review", "conflicting_signals"],
  ["Ma facture n’est jamais arrivée et mon colis est en retard.", "review", "conflicting_signals"],
  ["It never arrived.", "review", "no_match"],
  ["I never received my invoice.", "billing", "one_match"],
  ["I never received my parcel.", "delivery", "one_match"],
  ["Je n’ai jamais reçu ma facture.", "billing", "one_match"],
  ["Je n'ai jamais reçu mon colis.", "delivery", "one_match"],
  ["I never received my parcel and I was charged twice.", "review", "conflicting_signals"],
  ["Je n’ai jamais reçu de réponse au sujet de ma facture.", "review", "no_match"],
  ["Mi factura no llegó.", "billing", "one_match"],
  ["Mi paquete no llegó.", "delivery", "one_match"],
  ["No puedo iniciar sesión para descargar mi factura.", "access", "one_match"],
  ["Me cobraron dos veces.", "billing", "one_match"],
  ["No me cobraron dos veces.", "review", "no_match"],
  ["No me cobraron dos veces. Mi paquete no llegó.", "delivery", "one_match"],
  ["No me cobraron dos veces. Mi factura no llegó.", "billing", "one_match"],
  ["Mi paquete no llegó y me cobraron dos veces.", "review", "conflicting_signals"],
  ["No llegó.", "review", "no_match"],
]

// Match the reported problem. A noun alone may just provide context.
const problems = {
  billing: [
    /\b(?:factura no llego|(?<!\bno )me cobraron dos veces)\b/,
    /\b(?:invoice|bill) (?:is )?(?:wrong|missing|incorrect)\b/,
    /\b(?:invoice|bill) never arrived\b/,
    /\bi never received (?:my|the) (?:invoice|bill)\b/,
    /\bje n ai jamais recu (?:ma|la) facture\b/,
    /\bfacture (?:manque|est (?:incorrecte|fausse))\b/,
    /\bfacture n est jamais arrivee\b/,
    /\b(?:charged twice|debite[es]* deux fois)\b/,
  ],
  delivery: [
    /\bpaquete no llego\b/,
    /\b(?:shipment|parcel|package) (?:is )?(?:late|missing|lost)\b/,
    /\b(?:shipment|parcel|package) never arrived\b/,
    /\bi never received (?:my|the) (?:shipment|parcel|package)\b/,
    /\bje n ai jamais recu (?:mon|le) colis\b/,
    /\b(?:colis|livraison) (?:manque|est (?:en retard|perdu[e]?))\b/,
    /\b(?:colis|livraison) n est jamais arrivee?\b/,
  ],
  access: [
    /\bno puedo iniciar sesion\b/,
    /\b(?:cannot|can t|unable to) (?:sign in|log in)\b/,
    /\bpassword reset link (?:has )?expired\b/,
    /\b(?:connexion impossible|lien de connexion a expire)\b/,
  ],
}

function route(ticket) {
  const normalized = ticket.normalize("NFD").toLowerCase()
    .replace(/\p{M}/gu, "").replace(/[^a-z0-9]+/g, " ").trim()
  const matches = Object.keys(problems).filter(category =>
    problems[category].some(pattern => pattern.test(normalized))
  )
  if (matches.length === 1) return { route: matches[0], reason: "one_match" }
  return { route: "review", reason: matches.length ? "conflicting_signals" : "no_match" }
}

async function evaluate(predict) {
  let passed = 0
  let missedReviews = 0
  for (const [ticket, expected, expectedReason] of cases) {
    const { route: actual, reason } = await predict(ticket)
    if (actual === expected && (expectedReason === undefined || reason === expectedReason)) {
      passed++
    } else {
      console.log(JSON.stringify({ ticket, expected, actual, expectedReason, reason }))
      if (expected === "review" && actual !== "review") missedReviews++
    }
  }
  console.log(passed + "/" + cases.length + " passed | missed reviews: " + missedReviews)
  if (passed !== cases.length) process.exitCode = 1
}

// The ticket stays local. Only a fixed, public translation-review sample
// can be requested, and only with the explicit --demo switch.
async function demo(send = fetch) {
  const local = route("Ma facture n’est jamais arrivée et mon colis est en retard.")
  if (local.route !== "review" || local.reason !== "conflicting_signals") {
    throw Error("No simulated handoff: expected two conflicting signals")
  }
  const response = await send("https://taskmatch.ai/api/v1/protocols/mcp", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      "MCP-Protocol-Version": "2025-06-18"
    },
    redirect: "error",
    signal: AbortSignal.timeout(15000),
    body: JSON.stringify({
      jsonrpc: "2.0", id: 1, method: "tools/call",
      params: {name: "human_task_demo", arguments: {task_category: "translation_review"}}
    })
  })
  if (!response.ok) throw Error("Demo HTTP status " + response.status)
  const reply = await response.json()
  if (reply.jsonrpc !== "2.0" || reply.id !== 1 || reply.error || reply.result?.isError) {
    throw Error("Invalid demo response")
  }
  const block = reply.result?.content?.find(item => item.type === "text")
  if (!block || JSON.parse(block.text)?.demo !== true) throw Error("Demo mode not confirmed")
  return {local, simulation: {tool: "human_task_demo", category: "translation_review", demo: true}}
}

const args = process.argv.slice(2)
if (args[0] === "--demo") {
  if (args.length !== 1) throw Error("Use --demo on its own. No ticket text is accepted.")
  console.log(JSON.stringify(await demo(), null, 2))
} else if (args.length) {
  console.log(JSON.stringify(await route(args.join(" "))))
} else {
  await evaluate(route)
}
