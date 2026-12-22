package website.blackboard.pen;

import org.teavm.jso.dom.events.MouseEvent;
import org.teavm.jso.dom.html.HTMLElement;

/**
 * Where a pointer is, compared with an element.
 *
 * @param x 0 at the element's left edge and 1 at its right; less or more outside it
 * @param y 0 at the element's top edge and 1 at its bottom; less or more outside it
 */
record Position(double x, double y) {
    /**
     * Finds where a pointer is.
     *
     * @param event the pointer event
     * @param element the element
     * @return the position
     */
    static Position of(MouseEvent event, HTMLElement element) {
        var box = element.getBoundingClientRect();
        double x = (event.getClientX() - box.getLeft()) / (double) box.getWidth();
        double y = (event.getClientY() - box.getTop()) / (double) box.getHeight();
        return new Position(x, y);
    }
}
