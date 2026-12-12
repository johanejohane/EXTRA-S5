package com.app.helper;

public final class CdnHelper {
    private CdnHelper(){

    }
      /** {cdnBaseUrl}/patient/{id}/qrcode/{id}-qrcode.jpeg ; null si le CDN n'est pas configuré. */
    public static String qrCodeUrl(String cdnBaseUrl, int patientId) {
        if (cdnBaseUrl == null || cdnBaseUrl.isBlank()) {
            return null;
        }
        String base = cdnBaseUrl.trim();
        while (base.endsWith("/")) {
            base = base.substring(0, base.length() - 1);
        }
        return base + "/patient/" + patientId + "/qrcode/" + patientId + "-qrcode.jpeg";
    }
}
