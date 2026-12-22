package website.blackboard.pen;

import org.teavm.jso.dom.events.Event;
import org.teavm.jso.dom.xml.Element;

/**
 * Follows one mouse, finger or stylus at a time, from press to release.
 *
 * <p>Listens to the whole page, because in-place navigation and live updates replace elements.
 */
final class Drag {
    private static final int NO_POINTER = -1;

    private final Handler handler;
    private int pointerId = NO_POINTER;

    /** Decides what a gesture does. */
    interface Handler {
        /**
         * Chooses whether to follow a gesture.
         *
         * @param target the element that was pressed
         * @return whether to follow it
         */
        boolean accepts(Element target);

        /**
         * Starts a gesture.
         *
         * @param target the element that was pressed
         * @param pointer where it was pressed
         */
        void press(Element target, PointerEvent pointer);

        /**
         * Continues a gesture.
         *
         * @param pointer where the pointer is now
         */
        void move(PointerEvent pointer);

        /** Ends a gesture, however it came to an end. */
        void release();
    }

    /**
     * Creates a follower, which does nothing until {@link #listen()} is called.
     *
     * @param handler what to do with gestures
     */
    Drag(Handler handler) {
        this.handler = handler;
    }

    /** Starts listening. */
    void listen() {
        var document = Board.document();
        document.addEventListener("pointerdown", this::press);
        document.addEventListener("pointermove", this::move);
        document.addEventListener("pointerup", this::release);
        document.addEventListener("pointercancel", this::release);
    }

    /** Ends the gesture now, if there is one. The rest of it is ignored. */
    void stop() {
        if (pointerId != NO_POINTER) {
            pointerId = NO_POINTER;
            handler.release();
        }
    }

    private void press(Event event) {
        var pointer = (PointerEvent) event;
        var target = (Element) event.getTarget();
        if (!handler.accepts(target)) {
            return;
        }
        if (!pointer.isPrimary() || pointer.getButton() != 0) {
            return;
        }
        stop();
        pointerId = pointer.getPointerId();
        ((CapturingElement) (Object) target).setPointerCapture(pointerId);
        handler.press(target, pointer);
    }

    private void move(Event event) {
        var pointer = (PointerEvent) event;
        if (pointer.getPointerId() != pointerId) {
            return;
        }

        // Firefox does not report a release outside its window, only movement with nothing pressed.
        if (pointer.getButtons() == 0) {
            stop();
        } else {
            handler.move(pointer);
        }
    }

    private void release(Event event) {
        if (((PointerEvent) event).getPointerId() == pointerId) {
            stop();
        }
    }
}
