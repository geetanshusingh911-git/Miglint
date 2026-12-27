process.env.NEXT_TEST_WASM_DIR=require("path").dirname(require.resolve("@next/swc-wasm-nodejs"))
module.exports={outputFileTracingRoot:__dirname,experimental:{cpus:1},devIndicators:false}
