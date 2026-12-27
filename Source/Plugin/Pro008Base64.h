#pragma once
// Pro008Base64.h — Thin alias over abd::plugin::Base64Codec in ABDShared.
// Kept for backwards compatibility; prefers the shared codec.
#include <PluginWrapper/Base64Codec.h>

namespace abd::pro008::plugin
{
using abd::plugin::base64Encode;
using abd::plugin::base64Decode;
} // namespace abd::pro008::plugin
