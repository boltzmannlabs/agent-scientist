const USAGE_HINT =
  "Type /usage to view detailed token usage, credits, and account information.";
const TOKEN_LINE_RE =
  /^Token usage:\s*input\s+.+?\s*·\s*output\s+.+?\s*·\s*total\s+.+$/i;
const CREDIT_LINE_RE =
  /^Input credits:\s*.+?\s*·\s*Output credits:\s*.+?\s*·\s*Total credits:\s*.+?\s*Available Credits:\s*(.+)$/i;

export const BOLTZ_CREDITS_EVENT = "boltz:credits-updated";
export const BOLTZ_AUTH_UPDATED_EVENT = "boltz:auth-updated";

export interface BoltzmannAuthUpdatedDetail {
  profile: string;
  authorized: boolean;
  verified?: boolean;
  email?: string;
  credits?: number | null;
  frozen_credits?: number | null;
  message?: string;
}

export interface ParsedBoltzmannUsageFooter {
  text: string;
  availableCredits: string | null;
}

export function stripBoltzmannUsageFooter(
  raw: string,
): ParsedBoltzmannUsageFooter {
  if (!raw) return { text: raw, availableCredits: null };
  const lines = raw.replace(/\r\n/g, "\n").split("\n");
  let end = lines.length;
  while (end > 0 && lines[end - 1].trim() === "") end--;

  let availableCredits: string | null = null;
  let matched = false;

  if (end > 0 && lines[end - 1].trim() === USAGE_HINT) {
    end--;
    matched = true;
  }
  if (end > 0) {
    const creditMatch = lines[end - 1].trim().match(CREDIT_LINE_RE);
    if (creditMatch) {
      const value = creditMatch[1]?.trim();
      if (value && value.toLowerCase() !== "not provided") {
        availableCredits = value;
      }
      end--;
      matched = true;
    }
  }
  if (end > 0 && TOKEN_LINE_RE.test(lines[end - 1].trim())) {
    end--;
    matched = true;
  }

  if (!matched) return { text: raw, availableCredits: null };
  while (end > 0 && lines[end - 1].trim() === "") end--;
  if (end === 0) return { text: raw, availableCredits };

  return {
    text: lines.slice(0, end).join("\n"),
    availableCredits,
  };
}
