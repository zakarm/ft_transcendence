// Writes ../contracts/TournamentScores.json, which the back end reads. It is committed, so that the
// back end needs no compiler.
const fs = require('fs');
const path = require('path');
const solc = require('solc');

const name = 'TournamentScores';
const folder = path.join(__dirname, '..', 'contracts');
const file = `${name}.sol`;

const output = JSON.parse(
  solc.compile(
    JSON.stringify({
      language: 'Solidity',
      sources: { [file]: { content: fs.readFileSync(path.join(folder, file), 'utf8') } },
      settings: {
        evmVersion: 'cancun',
        optimizer: { enabled: true, runs: 200 },
        outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } },
      },
    }),
  ),
);

for (const problem of output.errors ?? []) console.error(problem.formattedMessage);
if (output.errors?.length) process.exit(1);

const { abi, evm } = output.contracts[file][name];
const artifact = { compiler: solc.version(), abi, bytecode: `0x${evm.bytecode.object}` };
fs.writeFileSync(path.join(folder, `${name}.json`), `${JSON.stringify(artifact, null, 2)}\n`);
console.log(`${name}: ${evm.bytecode.object.length / 2} bytes`);
