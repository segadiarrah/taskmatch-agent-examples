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
]

// Match the reported problem. A noun alone may just provide context.
const problems = {
  billing: [
    /\b(?:invoice|bill) (?:is )?(?:wrong|missing|incorrect)\b/,
    /\bfacture (?:manque|est (?:incorrecte|fausse))\b/,
    /\b(?:charged twice|debite[es]* deux fois)\b/,
  ],
  delivery: [
    /\b(?:shipment|parcel|package) (?:is )?(?:late|missing|lost)\b/,
    /\b(?:colis|livraison) (?:manque|est (?:en retard|perdu[e]?))\b/,
  ],
  access: [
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
  for (const [ticket, expected] of cases) {
    const actual = (await predict(ticket)).route
    if (actual === expected) {
      passed++
    } else {
      console.log(JSON.stringify({ ticket, expected, actual }))
      if (expected === "review") missedReviews++
    }
  }
  console.log(passed + "/" + cases.length + " passed | missed reviews: " + missedReviews)
  if (passed !== cases.length) process.exitCode = 1
}

const input = process.argv.slice(2).join(" ")
if (input) {
  console.log(JSON.stringify(await route(input)))
} else {
  await evaluate(route)
}
