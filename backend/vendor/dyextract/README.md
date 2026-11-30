# DyExtract parser attribution

This directory vendors `lib/core.js` from [Hartcher1996/DyExtract](https://github.com/Hartcher1996/DyExtract), an open-source Douyin share-link parser. The upstream source is distributed under the MIT License; the original license and copyright notice are retained in `LICENSE`.

The parser is invoked locally by `backend/douyin_resolver.js`. It uses unofficial Douyin web endpoints, so it may need updates when those endpoints change. The parser is only used to resolve pasted Douyin share links; normal Turbo and merchant-photo generation do not depend on it.
