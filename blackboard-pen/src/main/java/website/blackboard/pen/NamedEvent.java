package website.blackboard.pen;

import org.teavm.jso.JSClass;
import org.teavm.jso.JSObject;

/** An event that carries only its name, which TeaVM's bindings cannot create. */
@JSClass(name = "Event")
final class NamedEvent implements JSObject {
    /**
     * Creates the event.
     *
     * @param name the event's name
     */
    @SuppressWarnings("unused")
    NamedEvent(String name) {}
}
