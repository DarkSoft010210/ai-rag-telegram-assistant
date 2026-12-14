// The original message never enters the JSON export. Review the short operator note separately.
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
const routes = new Set(["individual", "unknown", "multiple", "ambiguous"]);

export function ticketFor(result, requestId, note) {
  if (result.route !== "operator" || !routes.has(result.reason) || !["ru", "en"].includes(result.lang)
      || !uuid.test(requestId) || !/^\d{4}\.(?:0[1-9]|1[0-2])$/.test(result.revision)) {
    throw new Error("record");
  }
  const summary = note.trim().replace(/\s+/gu, " ");
  const length = Array.from(summary).length;
  if (length < 8 || length > 240) throw new Error("length");
  if (/@|(?:\d[ ().+-]*){5,}|https?:|www\.|(?:^|\s)t\.me\/|[\p{Cc}\p{Cf}\p{Cs}]/iu.test(summary.normalize("NFKC"))) {
    throw new Error("details");
  }
  return Object.freeze({
    schema: "parcel.ticket.v1", request_id: requestId, language: result.lang,
    reason: result.reason, handbook: result.revision, summary,
  });
}
