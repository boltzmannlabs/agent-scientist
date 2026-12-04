export interface SessionMutationSnapshot {
  session_id: string;
  exists: boolean;
  runtime_revision: number;
  runtime_generation: number | null;
}

export interface SessionMutationIdentity {
  request_id: string;
  expected_revision: number;
  expected_generation?: number;
}

const DEFINITIVE_REFUSAL_RE =
  /revision_conflict|stale_generation|permission_denied|profile_mismatch|invalid_params|admission_conflict|session_busy|retained_receipts|runtime_coordination_required|unknown_execution|not_found|mutation_identity_required|session_has_children/;

function errorText(error: unknown): string {
  if (error && typeof error === "object") {
    const record = error as { message?: unknown; body?: unknown };
    const parts = [record.message, record.body].filter(
      (part): part is string => typeof part === "string" && part.length > 0,
    );
    if (parts.length > 0) return parts.join(" ");
  }
  return String(error);
}

export function createSessionMutationClient() {
  const pending = new Map<string, Promise<SessionMutationIdentity>>();

  return async function mutate<T>(
    key: string,
    read: () => Promise<SessionMutationSnapshot>,
    send: (identity: SessionMutationIdentity) => Promise<T>,
    importing = false,
  ): Promise<T> {
    let prepared = pending.get(key);
    if (!prepared) {
      prepared = read().then((snapshot) => {
        if (
          typeof snapshot?.exists !== "boolean" ||
          !Number.isSafeInteger(snapshot.runtime_revision) ||
          snapshot.runtime_revision < 0 ||
          (!importing && !snapshot.exists) ||
          (snapshot.exists &&
            (!Number.isSafeInteger(snapshot.runtime_generation) ||
              snapshot.runtime_generation! < 0))
        ) {
          throw new Error(
            "Session mutation snapshot unavailable; refresh before trying again",
          );
        }
        return {
          request_id: randomUuid(),
          expected_revision: snapshot.runtime_revision,
          ...(snapshot.exists
            ? { expected_generation: snapshot.runtime_generation! }
            : {}),
        };
      });
      pending.set(key, prepared);
    }
    let identity: SessionMutationIdentity;
    try {
      identity = await prepared;
    } catch (error) {
      pending.delete(key);
      throw error;
    }
    try {
      const result = await send(identity);
      const owner = sessionOwner(key);
      for (const other of [...pending.keys()]) {
        if (other === key || (owner && sessionOwner(other) === owner)) {
          pending.delete(other);
        }
      }
      return result;
    } catch (error) {
      if (DEFINITIVE_REFUSAL_RE.test(errorText(error))) {
        pending.delete(key);
      }
      throw error;
    }
  };
}

export function randomUuid(): string {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.getRandomValues === "function"
  ) {
    crypto.getRandomValues(bytes);
  } else {
    for (let index = 0; index < bytes.length; index += 1) {
      bytes[index] = Math.floor(Math.random() * 256);
    }
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function sessionOwner(key: string): string | null {
  try {
    const parsed = JSON.parse(key);
    return Array.isArray(parsed) && parsed.length > 2
      ? JSON.stringify(parsed.slice(0, 2))
      : null;
  } catch {
    return null;
  }
}
