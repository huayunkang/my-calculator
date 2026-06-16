# Third-Party Notices

This application is distributed under the GNU Affero General Public License
version 3. The complete corresponding source is the content of this repository.

## Texo / FormulaNet

- Project: https://github.com/alephpi/Texo
- Browser reference implementation: https://github.com/alephpi/Texo-web
- Model: https://huggingface.co/alephpi/FormulaNet
- Pinned model revision: `63e04c86fc96c2324811114351eeea8118bf6b28`
- License: GNU Affero General Public License version 3
- Copyright: Sicheng Mao and Texo contributors

The handwriting component uses the Texo FormulaNet model and follows its
documented image normalization and browser inference approach. Model weights
are downloaded by the user's browser on first use and are not stored in this
repository.

## Transformers.js

- Package: `@huggingface/transformers` version `3.7.5`
- Project: https://github.com/huggingface/transformers.js
- License: Apache License 2.0

The package is loaded on demand in the browser through a pinned esm.sh URL.

## ONNX Runtime Web

- Project: https://github.com/microsoft/onnxruntime
- License: MIT License

ONNX Runtime Web is used indirectly by Transformers.js for local model
inference. The tested default is its WebAssembly backend because the pinned
Texo model contains a MaxPool graph operation that is not currently compatible
with the WebGPU backend.

## Privacy

Handwriting strokes and uploaded images remain in the browser. Only the
recognized LaTeX text is returned to the Streamlit application after
recognition. No image, handwriting sample, or model input is stored by the
Python server.
