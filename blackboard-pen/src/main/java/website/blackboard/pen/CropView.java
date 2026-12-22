package website.blackboard.pen;

import org.teavm.jso.dom.html.HTMLElement;
import org.teavm.jso.dom.html.HTMLImageElement;
import org.teavm.jso.dom.html.HTMLInputElement;
import org.teavm.jso.file.File;

/**
 * The parts of the import page that the module uses.
 *
 * <p>Elements are looked up each time, because in-place navigation replaces them.
 */
final class CropView {
    /**
     * The far side of the photo. Distances are in steps of the sliders, each half a percent of the
     * photo, because whole numbers keep the compiled module small.
     */
    static final int END = 200;

    private CropView() {}

    /** An edge of the area to use. Its position is the value of a slider on the page. */
    enum Edge {
        LEFT("crop-left", 0),
        TOP("crop-top", 0),
        RIGHT("crop-right", END),
        BOTTOM("crop-bottom", END);

        private final String id;
        private final int start;

        Edge(String id, int start) {
            this.id = id;
            this.start = start;
        }

        /**
         * Tells whether this edge's slider is a given element.
         *
         * @param elementId the element's id
         * @return whether it is
         */
        boolean isSlider(String elementId) {
            return id.equals(elementId);
        }

        /**
         * Reads the edge's position.
         *
         * @return the distance from the left or top of the photo, in steps
         */
        int get() {
            return (int) Math.round(slider().getValueAsNumber() * 2);
        }

        /**
         * Moves the edge.
         *
         * @param steps the distance from the left or top of the photo
         */
        void set(int steps) {
            slider().setValueAsNumber(steps / 2.0);
        }

        private Slider slider() {
            return (Slider) (Object) Board.document().getElementById(id);
        }
    }

    /**
     * Finds one of the two fields that take a photo.
     *
     * @param id the field's id
     * @return the field, or {@code null} if this is not the import page
     */
    static HTMLInputElement field(String id) {
        return (HTMLInputElement) Board.document().getElementById(id);
    }

    /**
     * Finds the photo being cropped.
     *
     * @return the photo, or {@code null} if this is not the import page
     */
    static HTMLImageElement photo() {
        return (HTMLImageElement) Board.document().getElementById("crop-photo");
    }

    /** Hides the photo, and selects the whole of whichever comes next. */
    static void reset() {
        for (var edge : Edge.values()) {
            edge.set(edge.start);
        }
        drawArea();
        element("crop").setHidden(true);
        element("crop-problem").setHidden(true);
    }

    /**
     * Shows a photo from the device, ready to crop, or says that it cannot be shown.
     *
     * @param file the photo
     */
    static void show(File file) {
        // A new element each time, so that nothing is heard from an earlier photo. Not a clone,
        // which
        // would start by loading that photo again.
        var old = photo();
        var photo = (HTMLImageElement) Board.document().createElement("img");
        for (var name : new String[] {"id", "alt", "draggable"}) {
            photo.setAttribute(name, old.getAttribute(name));
        }
        old.getParentNode().replaceChild(photo, old);
        var url = ObjectUrls.createObjectURL(file);
        photo.addEventListener("load", event -> finish(photo, url, "crop"));
        photo.addEventListener("error", event -> finish(photo, url, "crop-problem"));
        photo.setSrc(url);
    }

    /** Draws the area where the sliders say that it is. */
    static void drawArea() {
        int left = Edge.LEFT.get();
        int top = Edge.TOP.get();
        int right = Edge.RIGHT.get();
        int bottom = Edge.BOTTOM.get();
        place("crop-above", 0, 0, END, top);
        place("crop-below", 0, bottom, END, END - bottom);
        place("crop-before", 0, top, left, bottom - top);
        place("crop-after", right, top, END - right, bottom - top);
        place("crop-frame", left, top, right - left, bottom - top);
        moveCorner("crop-top-left", left, top);
        moveCorner("crop-top-right", right, top);
        moveCorner("crop-bottom-left", left, bottom);
        moveCorner("crop-bottom-right", right, bottom);
    }

    private static void finish(HTMLImageElement photo, String url, String shown) {
        ObjectUrls.revokeObjectURL(url);
        if (photo == photo()) {
            element(shown).setHidden(false);
        }
    }

    private static void place(String id, int x, int y, int width, int height) {
        element(id).setAttribute("x", percent(x));
        element(id).setAttribute("y", percent(y));
        element(id).setAttribute("width", percent(width));
        element(id).setAttribute("height", percent(height));
    }

    /** Moves a corner, which is not part of the SVG because browsers would scroll when it is. */
    private static void moveCorner(String id, int x, int y) {
        var style = element(id).getStyle();
        style.setProperty("left", percent(x));
        style.setProperty("top", percent(y));
    }

    private static String percent(int steps) {
        return steps / 2 + (steps % 2 == 0 ? "%" : ".5%");
    }

    private static HTMLElement element(String id) {
        return Board.document().getElementById(id);
    }
}
