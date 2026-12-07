import {
  GET as relay,
  POST as relayPost,
} from "../../api/clinic/[[...path]]/route";
// Preserve the original provider callback URL. Django verifies the HMAC signature.
const context = () => ({
  params: Promise.resolve({ path: ["webhooks", "whatsapp"] }),
});
export const GET = (request) => relay(request, context());
export const POST = (request) => relayPost(request, context());
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
