"""Gemensamma konstanter för NollDödvikt-motorn."""

# 7 intressedimensioner (spec 3.1)
DIMS = [
    "matlagning",
    "tech",
    "praktisk",       # Praktisk/Nytto
    "estetik",
    "nordniva",       # Nördnivå
    "upplevelse",
    "forbrukningslyx",
]
N_DIMS = len(DIMS)
DIM_INDEX = {name: i for i, name in enumerate(DIMS)}

# Dimensioner som bär känslomässigt värde (används i TransactPen / emotional_score)
EMOTIONAL_DIMS = ["upplevelse", "estetik"]

# Givarens 4 superkrafter (spec 3.1), nycklar i boost_templates
SUPERPOWERS = ["transport", "research", "competence", "person"]

# Relationsbaserad startosäkerhet (spec 3.2 σ²-init):
#   partner vet du mest om (lägst varians) ... kollega minst (högst).
RELATION_BASE_VAR = {
    "partner": 0.25,
    "familj": 0.40,
    "van": 0.60,
    "kollega": 0.80,
}

# Krav på emotionellt värde vs ren nytta (spec 3.2, ω_emotion).
# Högst för partner & vän, lägre för familj & kollega -> styr TransactPen.
OMEGA_EMOTION = {
    "partner": 0.90,
    "familj": 0.50,
    "van": 0.80,
    "kollega": 0.40,
}