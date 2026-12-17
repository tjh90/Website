package website.blackboard.pen;

import org.teavm.jso.JSProperty;
import org.teavm.jso.dom.events.MouseEvent;

/** The parts of a pointer event that TeaVM's bindings lack. */
interface PointerEvent extends MouseEvent {
    /**
     * Identifies the mouse, finger or stylus.
     *
     * @return the identifier, the same for every event of one gesture
     */
    @JSProperty
    int getPointerId();

    /**
     * Tells the first finger from any others.
     *
     * @return whether this is the mouse, the stylus or the first finger
     */
    @JSProperty("isPrimary")
    boolean isPrimary();
}
