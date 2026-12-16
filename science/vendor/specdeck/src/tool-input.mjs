import {withCompactValidation} from './errors.mjs';

// Every tool boundary rejects unknown arguments and reports compact field errors.
// Nested structural objects declare strictness where they are defined.
export function strictToolInput(schema) {
  return withCompactValidation(schema.strict());
}
