package website.blackboard.pen;

import org.teavm.jso.JSObject;
import org.teavm.jso.JSProperty;

/** A slider's position as a number, which TeaVM's bindings lack. */
interface Slider extends JSObject {
    /**
     * Reads the position.
     *
     * @return the position
     */
    @JSProperty
    double getValueAsNumber();

    /**
     * Moves the slider.
     *
     * @param value the position
     */
    @JSProperty
    void setValueAsNumber(double value);
}
