import type { MetadataRoute } from "next";

/* The admin panel is not listed: naming its address here would tell everybody that it exists.
   Share links stay open to crawlers, or they would never see that they are not to be indexed. */
export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", disallow: ["/dashboard", "/reset"] } };
}
