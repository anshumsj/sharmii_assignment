db.calls.find(
  { batch: "caa8af58-f459-4e11-8fb8-7feb08d6e5a8", human: true },
  { _id: 0, customer: 1, reason: 1 }
).sort({ customer: 1 })
