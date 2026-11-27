import assert from "node:assert/strict"
import test from "node:test"
import { milestoneProgress, projectContract } from "./projectProgress.js"

test("released milestones keep their approval credit after payment", () => {
  const beforePayment = milestoneProgress([{ status: "approved" }, { status: "submitted" }, { status: "pending" }])
  const afterPayment = milestoneProgress([{ status: "released" }, { status: "submitted" }, { status: "pending" }])
  assert.deepEqual(afterPayment, beforePayment)
  assert.deepEqual(afterPayment, { total: 3, done: 1, awaitingReview: 1, percentage: 33 })
})

test("submitted work awaits approval rather than counting as done", () => {
  assert.deepEqual(milestoneProgress([{ status: "submitted" }, { status: "submitted" }, { status: "pending" }]),
    { total: 3, done: 0, awaitingReview: 2, percentage: 0 })
  assert.equal(milestoneProgress([{ status: "released" }, { status: "completed" }, { status: "approved" }]).percentage, 100)
})

test("no milestones have no completed work", () => {
  assert.deepEqual(milestoneProgress(), { total: 0, done: 0, awaitingReview: 0, percentage: 0 })
})

test("current active contract wins over obsolete or replacement offers", () => {
  const active = { projectId: "project", status: "active", created_at: "2026-11-26" }
  const contracts = [
    { projectId: "project", status: "rejected", created_at: "2026-11-27" },
    { projectId: "other", status: "active", created_at: "2026-11-27" },
    { projectId: "project", status: "pending_acceptance", created_at: "2026-11-27" },
    active,
  ]
  assert.equal(projectContract(contracts, "project"), active)
  assert.equal(projectContract([{ projectId: "project", status: "cancelled" }], "project"), undefined)
})
