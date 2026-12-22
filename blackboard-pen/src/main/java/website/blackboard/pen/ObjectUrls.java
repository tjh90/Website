package website.blackboard.pen;

import org.teavm.jso.JSClass;
import org.teavm.jso.JSObject;
import org.teavm.jso.file.Blob;

/** Temporary addresses for files on the visitor's device, which TeaVM's bindings lack. */
@JSClass(name = "URL")
final class ObjectUrls implements JSObject {
    private ObjectUrls() {}

    /**
     * Gives a file an address that works only on this page.
     *
     * @param file the file
     * @return the address
     */
    static native String createObjectURL(Blob file);

    /**
     * Releases an address, so that the browser can forget the file.
     *
     * @param url the address
     */
    static native void revokeObjectURL(String url);
}
