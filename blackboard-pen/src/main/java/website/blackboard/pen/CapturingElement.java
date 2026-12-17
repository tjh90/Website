package website.blackboard.pen;

import org.teavm.jso.JSObject;

/** An element's pointer capture, which TeaVM's bindings lack. */
interface CapturingElement extends JSObject {
    /**
     * Sends all further events of a gesture to this element, even from outside it.
     *
     * @param pointerId the pointer making the gesture
     */
    void setPointerCapture(int pointerId);
}
