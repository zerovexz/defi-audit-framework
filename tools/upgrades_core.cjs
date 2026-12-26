"use strict";

const fs = require("node:fs");
const { getStorageUpgradeReport } = require(
    "/packages/upgrades/node_modules/@openzeppelin/upgrades-core/dist/storage/index.js"
);
const { version } = require("/packages/upgrades/node_modules/@openzeppelin/upgrades-core/package.json");

const input = JSON.parse(fs.readFileSync(0, "utf8"));
const controls = ["candidate", "negative_control"];
for (const layout of Object.values(input)) {
    // The compiler records astId and declaration context. The validator uses src in explanations.
    for (const item of layout.storage) {
        item.src = item.contract;
    }
}
const checks = controls.map((control) => {
    const report = getStorageUpgradeReport(input.baseline, input[control], {
        unsafeSkipStorageCheck: false,
        unsafeAllowCustomTypes: false,
        unsafeAllowRenames: false,
    });
    return { control, compatible: report.pass, operation_kinds: report.ops.map((op) => op.kind) };
});
process.stdout.write(JSON.stringify({ version, checks }));
