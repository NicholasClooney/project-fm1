// SPDX-License-Identifier: MIT
// Reads placements.json (schema 1, shared by the M81 parts and the M82 phone page) and picks the
// flasher slot for one installed firmware. Pure functions, no I/O, no DOM: safe to import anywhere.

export const SECTOR = 0x1000;
/** Slots must sit above the boot area and below the key area, as the update protocol's own range. */
export const FIRST = 0x4000;
export const LIMIT = 0xff000;
export const VARIANTS = Object.freeze(["packed", "unpacked"]);

const HEX = /^0x[0-9a-fA-F]{1,8}$/;
const SHA = /^[0-9a-f]{64}$/;

export class PlacementError extends Error {}

/** The slot entry as a number, or a PlacementError saying what is wrong. */
function slotOf(entry, sectors, label) {
  if (typeof entry.slot !== "string" || !HEX.test(entry.slot)) throw new PlacementError(`${label}: slot is not a hex address`);
  const slot = Number.parseInt(entry.slot, 16);
  if (slot % SECTOR !== 0) throw new PlacementError(`${label}: slot ${entry.slot} is not sector aligned`);
  if (entry.sectors !== sectors) throw new PlacementError(`${label}: ${entry.sectors} sectors, the table says ${sectors}`);
  if (slot < FIRST || slot + sectors * SECTOR > LIMIT) throw new PlacementError(`${label}: slot ${entry.slot} is outside flash 0x${FIRST.toString(16)} to 0x${LIMIT.toString(16)}`);
  return slot;
}

/** Checks the whole table's shape. Returns it, or throws a PlacementError. */
export function validate(table) {
  if (!table || table.schema !== 1) throw new PlacementError("not a placements.json of schema 1");
  for (const v of VARIANTS) {
    const size = table.sizes?.[v];
    if (!Number.isInteger(size?.bytes) || !Number.isInteger(size?.sectors) || size.sectors * SECTOR < size.bytes) {
      throw new PlacementError(`sizes.${v} is missing or does not fit its sectors`);
    }
  }
  if (!Array.isArray(table.versions)) throw new PlacementError("versions is not a list");
  const seen = new Set();
  for (const version of table.versions) {
    if (!SHA.test(version?.sha256 ?? "")) throw new PlacementError("a version has no lowercase sha256");
    if (seen.has(version.sha256)) throw new PlacementError(`duplicate version ${version.sha256}`);
    seen.add(version.sha256);
    for (const v of VARIANTS) {
      const entry = version[v];
      if (entry?.status === "ok") slotOf(entry, table.sizes[v].sectors, `${version.name ?? version.sha256} ${v}`);
      else if (entry?.status !== "unsupported" || entry.slot != null) throw new PlacementError(`${version.name ?? version.sha256} ${v}: bad status`);
    }
  }
  return table;
}

/** The versions with at least one usable variant, for a picker. */
export function supported(table) {
  return table.versions.filter((v) => VARIANTS.some((x) => v[x].status === "ok"));
}

/**
 * The slot for a firmware (its package sha256) and a variant. Returns
 * `{ slot, sectors, bytes, variant, name, version }`. Throws a PlacementError whose message is
 * fit to show: unknown firmware, an unreviewed one, or an unsupported variant with its reason.
 */
export function pickSlot(table, sha256, variant = "unpacked") {
  validate(table);
  if (!VARIANTS.includes(variant)) throw new PlacementError(`unknown variant ${variant}`);
  const version = table.versions.find((v) => v.sha256 === String(sha256).toLowerCase());
  if (!version) throw new PlacementError("this firmware is not in the placement table");
  const entry = version[variant];
  const label = `${version.name ?? "firmware"} ${version.version ?? ""}`.trim();
  if (entry.status !== "ok") throw new PlacementError(`${label}: ${variant} flasher unsupported (${entry.reason ?? "no reason given"})`);
  if (version.reviewed !== true) throw new PlacementError(`${label}: needs review`);
  return {
    slot: slotOf(entry, table.sizes[variant].sectors, label),
    sectors: entry.sectors,
    bytes: table.sizes[variant].bytes,
    variant,
    name: version.name,
    version: version.version,
  };
}
